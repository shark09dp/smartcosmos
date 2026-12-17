import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk


class Plan(UUIDPk, Timestamps, Base):
    """Limites por plano. `None` em um limite = ilimitado (plano Personal)."""

    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    max_storage_bytes: Mapped[int | None] = mapped_column(BigInteger)
    max_lights_per_stack: Mapped[int | None] = mapped_column(Integer)
    max_export_px: Mapped[int | None] = mapped_column(Integer)
    full_stacks_month: Mapped[int | None] = mapped_column(Integer)
    ai_reports_month: Mapped[int | None] = mapped_column(Integer)
    retention_days_raw: Mapped[int | None] = mapped_column(Integer)
    priority: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    features: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class UsageCounter(UUIDPk, Base):
    """Uso por usuário e período (AAAA-MM). Armazenamento é cumulativo: vive no período fixo "total"."""

    __tablename__ = "usage_counters"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_usage_user_period"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    storage_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    full_stacks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_reports: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cpu_seconds: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)


class QuotaReservation(UUIDPk, Base):
    """Reserva feita antes de um upload/job; efetivada (vira uso) ou liberada. Vencida, o beat a remove."""

    __tablename__ = "quota_reservations"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
