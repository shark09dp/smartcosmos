"""Alvos personalizados (RA/Dec digitados): chave "custom:<uuid>", sempre do próprio usuário."""
import uuid

from sqlalchemy import select

from ..models.sky import CustomTarget
from .astro.night import ResolvedTarget

PREFIX = "custom:"


def key_of(t: CustomTarget) -> str:
    return f"{PREFIX}{t.id}"


def to_resolved(t: CustomTarget) -> ResolvedTarget:
    return ResolvedTarget(key_of(t), t.name, t.kind, t.ra_hours, t.dec_deg)


async def load(db, user_id: uuid.UUID, key: str | None) -> CustomTarget | None:
    """O alvo se a chave for "custom:<id>" e pertencer ao usuário; None em qualquer outro caso."""
    if not key or not key.startswith(PREFIX):
        return None
    try:
        tid = uuid.UUID(key[len(PREFIX):])
    except ValueError:
        return None
    t = await db.get(CustomTarget, tid)
    return t if t is not None and t.user_id == user_id else None


async def resolve(db, user_id: uuid.UUID, key: str | None) -> ResolvedTarget | None:
    t = await load(db, user_id, key)
    return to_resolved(t) if t else None


async def list_for(db, user_id: uuid.UUID) -> list[CustomTarget]:
    q = select(CustomTarget).where(CustomTarget.user_id == user_id).order_by(CustomTarget.name)
    return list((await db.execute(q)).scalars().all())
