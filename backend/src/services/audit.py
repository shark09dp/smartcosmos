"""Auditoria: chame `record(...)` ANTES do commit da própria ação. Nunca passe senha, token ou chave em `details`."""
import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.ai import AuditLog

_FORBIDDEN = ("password", "senha", "token", "api_key", "secret", "key")


def _clean(details: dict) -> dict:
    return {k: v for k, v in details.items() if not any(f in k.lower() for f in _FORBIDDEN)}


async def record(
    db: AsyncSession,
    action: str,
    *,
    actor_id: uuid.UUID | None,
    target: str | None = None,
    details: dict | None = None,
    request: Request | None = None,
) -> None:
    ip = request.client.host if request and request.client else None
    db.add(AuditLog(actor_id=actor_id, action=action, target=target, details=_clean(details or {}), ip=ip))
