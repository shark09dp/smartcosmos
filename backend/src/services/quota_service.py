"""Cotas por plano: reservar ANTES (upload/job), efetivar ao concluir, liberar se falhar.

A reserva trava a linha de uso do usuário (`SELECT ... FOR UPDATE`), então dois pedidos simultâneos não passam juntos do
limite. Reserva vencida (o cliente sumiu no meio do upload) é apagada pelo beat (`expire_reservations`).
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.plan import Plan, QuotaReservation, UsageCounter
from ..models.user import User

TOTAL_PERIOD = "total"

# tipo de cota -> (coluna de limite no plano, coluna de uso, cumulativa?)
KINDS: dict[str, tuple[str, str, bool]] = {
    "storage_bytes": ("max_storage_bytes", "storage_bytes", True),
    "full_stacks": ("full_stacks_month", "full_stacks", False),
    "ai_reports": ("ai_reports_month", "ai_reports", False),
}

LABELS = {
    "storage_bytes": "Armazenamento",
    "full_stacks": "Empilhamentos em alta resolução no mês",
    "ai_reports": "Relatórios do Copiloto no mês",
}


class QuotaExceeded(Exception):
    def __init__(self, kind: str, limit: int, used: int, requested: int):
        self.kind, self.limit, self.used, self.requested = kind, limit, used, requested
        super().__init__(f"{LABELS[kind]}: limite do plano atingido ({used} usados + {requested} pedidos > {limit}).")


def current_period(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y-%m")


def _period_for(kind: str) -> str:
    return TOTAL_PERIOD if KINDS[kind][2] else current_period()


async def _locked_counter(db: AsyncSession, user_id: uuid.UUID, period: str) -> UsageCounter:
    await db.execute(
        insert(UsageCounter).values(id=uuid.uuid4(), user_id=user_id, period=period).on_conflict_do_nothing(constraint="uq_usage_user_period")
    )
    row = await db.execute(
        select(UsageCounter).where(UsageCounter.user_id == user_id, UsageCounter.period == period).with_for_update()
    )
    return row.scalar_one()


async def _reserved(db: AsyncSession, user_id: uuid.UUID, kind: str) -> int:
    now = datetime.now(timezone.utc)
    total = await db.scalar(
        select(func.coalesce(func.sum(QuotaReservation.amount), 0)).where(
            QuotaReservation.user_id == user_id, QuotaReservation.kind == kind, QuotaReservation.expires_at > now
        )
    )
    return int(total or 0)


async def reserve(db: AsyncSession, user: User, kind: str, amount: int, ttl_minutes: int = 60) -> QuotaReservation:
    if kind not in KINDS or amount <= 0:
        raise ValueError("tipo de cota ou quantidade inválida")
    limit_col, used_col, _ = KINDS[kind]
    plan = await db.get(Plan, user.plan_id)
    counter = await _locked_counter(db, user.id, _period_for(kind))
    limit = getattr(plan, limit_col)
    if limit is not None:
        used = int(getattr(counter, used_col)) + await _reserved(db, user.id, kind)
        if used + amount > limit:
            raise QuotaExceeded(kind, int(limit), used, amount)
    res = QuotaReservation(
        user_id=user.id, kind=kind, amount=amount, expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
    )
    db.add(res)
    await db.flush()
    return res


async def commit(db: AsyncSession, user: User, reservation_id: uuid.UUID, actual_amount: int | None = None) -> None:
    """Efetiva a reserva: o uso real (pode ser menor que o reservado) entra no contador."""
    res = await db.get(QuotaReservation, reservation_id)
    if res is None or res.user_id != user.id:
        raise LookupError("reserva inexistente")
    _, used_col, _ = KINDS[res.kind]
    counter = await _locked_counter(db, user.id, _period_for(res.kind))
    setattr(counter, used_col, getattr(counter, used_col) + (res.amount if actual_amount is None else actual_amount))
    await db.delete(res)
    await db.flush()


async def record(db: AsyncSession, user: User, kind: str, amount: int) -> None:
    """Soma uso sem reserva (só quando a reserva já venceu e o trabalho terminou): não barra pelo limite."""
    if amount <= 0:
        return
    _, used_col, _ = KINDS[kind]
    counter = await _locked_counter(db, user.id, _period_for(kind))
    setattr(counter, used_col, getattr(counter, used_col) + amount)
    await db.flush()


async def release(db: AsyncSession, user: User, reservation_id: uuid.UUID) -> None:
    await db.execute(delete(QuotaReservation).where(QuotaReservation.id == reservation_id, QuotaReservation.user_id == user.id))


async def free_storage(db: AsyncSession, user: User, amount: int) -> None:
    """Devolve espaço ao apagar arquivos."""
    counter = await _locked_counter(db, user.id, TOTAL_PERIOD)
    counter.storage_bytes = max(0, counter.storage_bytes - amount)


async def expire_reservations(db: AsyncSession) -> int:
    result = await db.execute(delete(QuotaReservation).where(QuotaReservation.expires_at <= datetime.now(timezone.utc)))
    return result.rowcount or 0


async def summary(db: AsyncSession, user: User) -> dict:
    plan = await db.get(Plan, user.plan_id)
    rows = (
        await db.execute(
            select(UsageCounter).where(UsageCounter.user_id == user.id, UsageCounter.period.in_([TOTAL_PERIOD, current_period()]))
        )
    ).scalars().all()
    by_period = {r.period: r for r in rows}
    items = []
    for kind, (limit_col, used_col, cumulative) in KINDS.items():
        counter = by_period.get(TOTAL_PERIOD if cumulative else current_period())
        items.append(
            {
                "kind": kind,
                "label": LABELS[kind],
                "used": int(getattr(counter, used_col)) if counter else 0,
                "reserved": await _reserved(db, user.id, kind),
                "limit": getattr(plan, limit_col),
            }
        )
    return {
        "plan": {"code": plan.code, "name": plan.name, "max_lights_per_stack": plan.max_lights_per_stack, "max_export_px": plan.max_export_px},
        "period": current_period(),
        "items": items,
    }
