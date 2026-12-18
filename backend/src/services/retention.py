"""Retenção dos originais (RAW/FITS) pelo plano: `retention_days_raw` dias depois do envio, o arquivo original sai.

Só em sessões que já têm um empilhamento pronto (o trabalho não se perde). Ficam miniatura, prévia, métricas,
empilhamentos e tratamentos; o frame vira `archived` e a cota de armazenamento volta. A tela avisa antes
(`expires_at` em cada frame, com o link para baixar o original).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.plan import Plan
from ..models.processing import AstroFrame, ProcessingJob
from ..models.user import User
from . import notifications, quota_service, storage


async def archive_expired(db: AsyncSession, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    removed = 0
    per_user: dict = {}
    plans = (await db.execute(select(Plan).where(Plan.retention_days_raw.is_not(None)))).scalars().all()
    stacked = select(ProcessingJob.session_id).where(ProcessingJob.kind == "stack", ProcessingJob.status == "done")
    for plan in plans:
        limit = now - timedelta(days=plan.retention_days_raw)
        rows = (await db.execute(
            select(AstroFrame, User).join(User, User.id == AstroFrame.user_id)
            .where(User.plan_id == plan.id, AstroFrame.created_at < limit, AstroFrame.status != "archived",
                   AstroFrame.session_id.in_(stacked)).with_for_update(of=AstroFrame)
        )).all()
        for frame, user in rows:
            storage.delete(frame.path)
            freed = frame.size_bytes
            frame.status = "archived"
            frame.error = f"Original apagado em {now:%d/%m/%Y} pela retenção do plano ({plan.retention_days_raw} dias)."
            frame.size_bytes = 0
            if freed:
                await quota_service.free_storage(db, user, freed)
            removed += 1
            per_user[user.id] = per_user.get(user.id, 0) + 1
    for user_id, n in per_user.items():
        notifications.add(db, user_id, "retention", f"{n} original(is) arquivado(s) pela retenção do plano",
                          "Os empilhamentos, tratamentos e prévias continuam disponíveis.", "/processar")
    return removed
