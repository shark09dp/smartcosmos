"""Avisos dentro do app (sino do topo) e os lembretes de eventos do calendário.

Sem e-mail: o projeto não tem SMTP configurado (ver BACKLOG). O navegador também mostra a notificação do sistema
quando a aba está aberta e a pessoa permitiu.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.sky import AstroEvent, EventAlert, Notification

KEEP_DAYS = 90  # avisos lidos mais velhos que isso saem
LATE_LIMIT = timedelta(hours=6)  # lembrete atrasado (worker parado) só vale até 6 h depois do pico


def add(db: AsyncSession, user_id: uuid.UUID, kind: str, title: str, body: str = "", link: str | None = None) -> Notification:
    n = Notification(user_id=user_id, kind=kind, title=title[:160], body=body[:600], link=link)
    db.add(n)
    return n


def _when(ev: AstroEvent, now: datetime) -> str:
    hours = (ev.peak_at - now).total_seconds() / 3600
    if hours <= 0:
        return "acontecendo agora"
    if hours < 1:
        return "em menos de 1 hora"
    if hours < 36:
        return f"em cerca de {round(hours)} h"
    return f"em {round(hours / 24)} dias"


async def send_due_alerts(db: AsyncSession, now: datetime | None = None) -> int:
    """Cria o aviso dos lembretes cujo horário chegou (pico - antecedência) e marca como enviados."""
    now = now or datetime.now(timezone.utc)
    rows = (await db.execute(
        select(EventAlert, AstroEvent).join(AstroEvent, AstroEvent.id == EventAlert.event_id)
        .where(EventAlert.notified_at.is_(None), AstroEvent.peak_at > now - LATE_LIMIT)
    )).all()
    sent = 0
    for alert, ev in rows:
        if ev.peak_at - timedelta(hours=alert.remind_hours_before) > now:
            continue
        add(db, alert.user_id, "event_alert", f"{ev.title}: {_when(ev, now)}", ev.summary, f"/calendario?evento={ev.id}")
        alert.notified_at = now
        sent += 1
    # Faxina: lidos antigos saem.
    await db.execute(delete(Notification).where(Notification.read_at.is_not(None), Notification.created_at < now - timedelta(days=KEEP_DAYS)))
    return sent
