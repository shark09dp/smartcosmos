"""Fila de processamento: envio das tarefas, progresso e cancelamento (Redis), e o fechamento do job com as cotas.

- A API cria o `ProcessingJob` já com as reservas de cota, faz commit e só então chama `enqueue` (o worker acha o job).
- O worker publica o progresso no Redis (`job:<id>`, expira em 1 dia) e checa o pedido de cancelamento
  (`job:<id>:cancel`) a cada passo. No fim, `finish` confirma as cotas pelo uso real; `fail` libera tudo.
"""
import asyncio
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..models.processing import ProcessingJob
from ..models.user import User
from . import quota_service, storage

TASKS = {
    "analyze": ("src.workers.processing_tasks.analyze_frame", "light"),
    "stack": ("src.workers.processing_tasks.run_stack", "heavy"),
    "process": ("src.workers.processing_tasks.run_process", "heavy"),
    "process_preview": ("src.workers.processing_tasks.run_process", "light"),
    "copilot": ("src.workers.processing_tasks.run_copilot", "ai"),
    "treatment_ai": ("src.workers.processing_tasks.run_copilot", "ai"),
    "analysis": ("src.workers.processing_tasks.run_analysis", "light"),
    "night_copilot": ("src.workers.processing_tasks.run_copilot", "ai"),
    "photo_review": ("src.workers.visual_tasks.run_photo_review", "ai"),
    "creative": ("src.workers.visual_tasks.run_creative", "ai"),
}
PROGRESS_TTL_S = 24 * 3600


class Cancelled(Exception):
    pass


def _send(task: str, args: list) -> None:
    from ..workers.celery_app import celery_app

    name, queue = TASKS[task]
    celery_app.send_task(name, args=args, queue=queue)


async def enqueue(task: str, *args) -> None:
    """Põe a tarefa na fila (em thread: o cliente do Celery é síncrono). Os testes trocam esta função."""
    await asyncio.to_thread(_send, task, [str(a) for a in args])


# ------------------------------------------------------------------ progresso (Redis)

_aredis = None


def _async_redis():
    global _aredis
    if _aredis is None:
        import redis.asyncio as aioredis

        _aredis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _aredis


async def read_progress(job_id: uuid.UUID) -> dict | None:
    try:
        raw = await _async_redis().get(f"job:{job_id}")
    except Exception:
        return None
    return json.loads(raw) if raw else None


async def request_cancel(job_id: uuid.UUID) -> None:
    try:
        await _async_redis().set(f"job:{job_id}:cancel", "1", ex=PROGRESS_TTL_S)
    except Exception:
        pass


class ProgressReporter:
    """Usado no worker (síncrono). Chame `report(etapa, fração)`; levanta `Cancelled` se pediram para parar."""

    def __init__(self, job_id: uuid.UUID | str, start: float = 0.0, end: float = 1.0):
        import redis

        self.job_id = str(job_id)
        self.r = redis.from_url(settings.REDIS_URL, decode_responses=True)
        self.start, self.end = start, end

    def __call__(self, stage: str, fraction: float) -> None:
        pct = round(100 * (self.start + (self.end - self.start) * max(0.0, min(1.0, fraction))))
        try:
            self.r.set(f"job:{self.job_id}", json.dumps({"stage": stage, "progress": pct}), ex=PROGRESS_TTL_S)
            cancelled = self.r.get(f"job:{self.job_id}:cancel")
        except Exception:
            cancelled = None
        if cancelled:
            raise Cancelled()


# ------------------------------------------------------------------ fechamento (worker, assíncrono)

async def start(db: AsyncSession, job_id: uuid.UUID) -> ProcessingJob | None:
    """Marca como em andamento. None se o job sumiu ou já terminou (tarefa repetida pelo acks_late)."""
    job = await db.get(ProcessingJob, job_id, with_for_update=True)
    if job is None or job.status not in ("queued", "running"):
        return None
    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    await db.commit()
    return job


async def finish(db: AsyncSession, job_id: uuid.UUID, result: dict, storage_bytes: int = 0) -> None:
    job = await db.get(ProcessingJob, job_id, with_for_update=True)
    if job is None:
        return
    user = await db.get(User, job.user_id)
    for kind, res_id in (job.reservations or {}).items():
        try:
            actual = storage_bytes if kind == "storage_bytes" else None
            await quota_service.commit(db, user, uuid.UUID(res_id), actual)
        except LookupError:
            # Reserva vencida e limpa pelo beat (job longo demais): o uso real entra assim mesmo, sem barrar.
            await quota_service.record(db, user, kind, storage_bytes if kind == "storage_bytes" else 1)
    job.status = "done"
    job.result = result
    job.storage_bytes = storage_bytes
    job.progress = 100
    job.reservations = {}
    job.finished_at = datetime.now(timezone.utc)
    if job.started_at:
        job.duration_s = round((job.finished_at - job.started_at).total_seconds(), 1)
    await db.commit()


async def fail(db: AsyncSession, job_id: uuid.UUID, message: str, cancelled: bool = False) -> None:
    job = await db.get(ProcessingJob, job_id, with_for_update=True)
    if job is None:
        return
    user = await db.get(User, job.user_id)
    for res_id in (job.reservations or {}).values():
        await quota_service.release(db, user, uuid.UUID(res_id))
    storage.delete_tree(storage.job_rel(job.user_id, job.session_id, job.id))
    job.status = "cancelled" if cancelled else "failed"
    job.error = message[:500]
    job.reservations = {}
    job.finished_at = datetime.now(timezone.utc)
    await db.commit()
