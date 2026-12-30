import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk

AI_PROVIDERS = ("gemini", "anthropic")
AI_TASKS = ("copilot_report", "frame_tips", "session_advice", "treatment_advice", "help_answer", "photo_review", "creative_image")


class AIProvider(UUIDPk, Timestamps, Base):
    """Uma chave por provedor, do sistema (docs/DECISOES.md D-002). A chave só existe criptografada (`api_key_encrypted`).
    `tenant_id` nulo = chave do sistema; preenchido = chave de uma organização (pós-MVP, não usado)."""

    __tablename__ = "ai_providers"
    __table_args__ = (UniqueConstraint("provider", "tenant_id", name="uq_ai_provider_tenant"),)

    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    label: Mapped[str] = mapped_column(String(60), nullable=False)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    key_last4: Mapped[str | None] = mapped_column(String(4))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Gemini: só plano pago não usa os dados para treino. Obrigatório em LICENSE_MODE=commercial (BL-002).
    paid_tier_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    monthly_budget_usd: Mapped[float | None] = mapped_column(Numeric(10, 2))
    available_models: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_test_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_test_message: Mapped[str | None] = mapped_column(String(300))
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AITaskRouting(UUIDPk, Timestamps, Base):
    """Qual provedor/modelo atende cada tarefa em cada plano, com reserva (fallback)."""

    __tablename__ = "ai_task_routing"
    __table_args__ = (UniqueConstraint("task", "plan_id", name="uq_ai_routing_task_plan"),)

    task: Mapped[str] = mapped_column(String(40), nullable=False)
    plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    fallback_provider: Mapped[str | None] = mapped_column(String(20))
    fallback_model: Mapped[str | None] = mapped_column(String(120))
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=1200, nullable=False)
    temperature: Mapped[float] = mapped_column(Numeric(3, 2), default=0.3, nullable=False)


class AIUsageLog(UUIDPk, Base):
    __tablename__ = "ai_usage_log"

    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    task: Mapped[str] = mapped_column(String(40), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_estimate_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True, nullable=False)


class AppSetting(Base):
    """Configurações gerais da plataforma (chave/valor). Ex.: `ai_enabled` (interruptor geral do Copiloto)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class AuditLog(UUIDPk, Base):
    """Só inserção. Nunca grave senha, token ou chave em `details`."""

    __tablename__ = "audit_log"

    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    target: Mapped[str | None] = mapped_column(String(120))
    details: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True, nullable=False)
