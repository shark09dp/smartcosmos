"""Tarefas Celery. Executores síncronos que abrem o próprio motor assíncrono (NullPool) por tarefa."""
import asyncio
import socket
import time

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from ..core.config import settings
from ..services import quota_service
from .celery_app import celery_app


def _ping(queue: str) -> dict:
    return {"queue": queue, "worker": socket.gethostname(), "at": time.time()}


@celery_app.task(name="src.workers.tasks.ping_light")
def ping_light() -> dict:
    return _ping("light")


@celery_app.task(name="src.workers.tasks.ping_heavy")
def ping_heavy() -> dict:
    return _ping("heavy")


@celery_app.task(name="src.workers.tasks.ping_ai")
def ping_ai() -> dict:
    return _ping("ai")


async def _expire() -> int:
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as db:
            n = await quota_service.expire_reservations(db)
            await db.commit()
            return n
    finally:
        await engine.dispose()


@celery_app.task(name="src.workers.tasks.expire_quota_reservations")
def expire_quota_reservations() -> int:
    """Hora em hora (beat): apaga reservas de cota vencidas (upload abandonado no meio)."""
    return asyncio.run(_expire())


PING_TASKS = {"light": ping_light, "heavy": ping_heavy, "ai": ping_ai}
