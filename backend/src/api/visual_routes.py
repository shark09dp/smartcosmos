"""IA que vê (avaliação do tratamento) e modo criativo. A foto vai ao provedor de IA configurado (D-012); a tela avisa.

As duas partem de um tratamento pronto (prévia ou versão final) e rodam na fila `ai`.
"""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from ..core.auth import DB, CurrentUser
from ..models.processing import ProcessingJob
from ..models.sky import ImagingSession
from ..schemas.processing import CreativeIn, JobOut
from ..services import creative, jobs, photo_review, quota_service
from ..services.ai import router as ai_router
from ..services.imaging_options import SURFACE_PRESETS
from .processing_routes import _delete_job, _job_out, _own_job, _quota_error

router = APIRouter(tags=["visual"])

CREATIVE_BYTES = 12_000_000


async def _treated(db, user, job_id: uuid.UUID) -> ProcessingJob:
    j = await _own_job(db, user, job_id)
    if j.kind not in ("process", "process_preview") or j.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "Escolha um tratamento concluído.")
    return j


async def _create(db, user, source: ProcessingJob, kind: str, params: dict, reserve: dict[str, int]) -> JobOut:
    running = await db.scalar(select(ProcessingJob.id).where(ProcessingJob.source_job_id == source.id, ProcessingJob.kind == kind,
                                                             ProcessingJob.status.in_(["queued", "running"])))
    if running:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um pedido igual em andamento para esta imagem.")
    reservations = {}
    try:
        for name, amount in reserve.items():
            reservations[name] = str((await quota_service.reserve(db, user, name, amount, ttl_minutes=60)).id)
    except quota_service.QuotaExceeded as exc:
        await db.rollback()
        raise _quota_error(exc)
    job = ProcessingJob(user_id=user.id, session_id=source.session_id, kind=kind, source_job_id=source.id, params=params, reservations=reservations)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue(kind, job.id)
    s = await db.get(ImagingSession, source.session_id)
    return await _job_out(job, s.title if s else None)


@router.get("/creative/options")
async def creative_options(user: CurrentUser, db: DB):
    blocker = await ai_router.image_blocker(db, user)
    return {
        "formats": [{"key": k, "label": v["label"], "size": v["size"]} for k, v in creative.FORMATS.items()],
        "styles": [{"key": k, "label": v["label"], "colors": ["#%02x%02x%02x" % c for c in v["colors"]]} for k, v in creative.STYLES.items()],
        "targets": [{"key": k, "label": v} for k, v in creative.CLEANUP_TARGETS.items()],
        "ai_images": blocker is None, "ai_images_reason": blocker,
    }


@router.post("/jobs/{job_id}/review", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def review_photo(job_id: uuid.UUID, user: CurrentUser, db: DB):
    """A IA olha o tratamento e sugere ajustes. Nada é aplicado sozinho."""
    j = await _treated(db, user, job_id)
    stack = await db.get(ProcessingJob, j.source_job_id) if j.source_job_id else None
    if stack is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "O empilhamento de origem não está disponível.")
    for old in (await db.execute(select(ProcessingJob).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "photo_review",
                                                             ProcessingJob.status.in_(["done", "failed", "cancelled"])))).scalars().all():
        await _delete_job(db, user, old)
    preset, values = j.params.get("preset", "natural"), j.params.get("params") or {}
    subject = ((stack.params or {}).get("hints") or {}).get("target_name")
    prompt = photo_review.build_prompt(preset, values, subject, ((j.result or {}).get("report") or {}).get("quality"))
    return await _create(db, user, j, "photo_review", {"preset": preset, "params": values, "prompt": prompt}, {"ai_reports": 1})


@router.post("/jobs/{job_id}/creative", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_creative(job_id: uuid.UUID, data: CreativeIn, user: CurrentUser, db: DB):
    j = await _treated(db, user, job_id)
    uses_ai = data.kind == "cleanup" or data.background == "ai"
    if uses_ai:
        reason = await ai_router.image_blocker(db, user)
        if reason:
            raise HTTPException(status.HTTP_409_CONFLICT, reason)
    params = data.model_dump()
    params["surface"] = j.params.get("preset") in SURFACE_PRESETS
    return await _create(db, user, j, "creative", params, {"storage_bytes": CREATIVE_BYTES, **({"ai_reports": 1} if uses_ai else {})})
