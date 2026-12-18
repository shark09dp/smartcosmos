"""Lembretes de eventos e avisos no app (sino). Tudo do próprio usuário; de outra pessoa responde 404."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from ..core.auth import DB, CurrentUser
from ..models.sky import AstroEvent, EventAlert, Notification

router = APIRouter(tags=["notifications"])

MAX_ALERTS = 300


class AlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    remind_hours_before: int = Field(default=24, ge=0, le=24 * 14)


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: uuid.UUID
    remind_hours_before: int
    notified_at: datetime | None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    body: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


@router.get("/event-alerts", response_model=list[AlertOut])
async def list_alerts(user: CurrentUser, db: DB):
    return (await db.execute(select(EventAlert).where(EventAlert.user_id == user.id))).scalars().all()


@router.put("/events/{event_id}/alert", response_model=AlertOut)
async def set_alert(event_id: uuid.UUID, data: AlertIn, user: CurrentUser, db: DB):
    """Cria ou troca a antecedência do lembrete. Trocar a antecedência reabre o lembrete (avisa de novo)."""
    ev = await db.get(AstroEvent, event_id)
    if ev is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evento não encontrado.")
    if ev.peak_at < datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este evento já passou.")
    alert = await db.scalar(select(EventAlert).where(EventAlert.user_id == user.id, EventAlert.event_id == event_id))
    if alert is None:
        count = await db.scalar(select(func.count()).select_from(EventAlert).where(EventAlert.user_id == user.id))
        if count >= MAX_ALERTS:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Limite de {MAX_ALERTS} lembretes.")
        alert = EventAlert(user_id=user.id, event_id=event_id)
        db.add(alert)
    alert.remind_hours_before = data.remind_hours_before
    alert.notified_at = None
    await db.commit()
    await db.refresh(alert)
    return alert


@router.delete("/events/{event_id}/alert", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(event_id: uuid.UUID, user: CurrentUser, db: DB):
    alert = await db.scalar(select(EventAlert).where(EventAlert.user_id == user.id, EventAlert.event_id == event_id))
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lembrete não encontrado.")
    await db.delete(alert)
    await db.commit()


@router.get("/notifications")
async def list_notifications(user: CurrentUser, db: DB, limit: int = 30):
    limit = max(1, min(limit, 100))
    items = (await db.execute(select(Notification).where(Notification.user_id == user.id)
                              .order_by(Notification.created_at.desc()).limit(limit))).scalars().all()
    unread = await db.scalar(select(func.count()).select_from(Notification)
                             .where(Notification.user_id == user.id, Notification.read_at.is_(None)))
    return {"items": [NotificationOut.model_validate(n).model_dump(mode="json") for n in items], "unread": unread}


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def read_all(user: CurrentUser, db: DB):
    await db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
                     .values(read_at=datetime.now(timezone.utc)))
    await db.commit()


async def _own(db, user, notification_id: uuid.UUID) -> Notification:
    n = await db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aviso não encontrado.")
    return n


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
async def read_one(notification_id: uuid.UUID, user: CurrentUser, db: DB):
    n = await _own(db, user, notification_id)
    if n.read_at is None:
        n.read_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(n)
    return n


@router.delete("/notifications/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(notification_id: uuid.UUID, user: CurrentUser, db: DB):
    await db.delete(await _own(db, user, notification_id))
    await db.commit()
