import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProviderName = Literal["gemini", "anthropic"]
TaskName = Literal["copilot_report", "frame_tips", "session_advice", "treatment_advice", "help_answer", "photo_review", "creative_image"]


class AdminUserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    plan_code: str
    is_active: bool
    is_superadmin: bool
    created_at: datetime
    last_login_at: datetime | None


class AdminUserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str | None = None
    is_active: bool | None = None
    is_superadmin: bool | None = None


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    max_storage_bytes: int | None
    max_lights_per_stack: int | None
    max_export_px: int | None
    full_stacks_month: int | None
    ai_reports_month: int | None
    retention_days_raw: int | None
    priority: int


class PlanUpdate(BaseModel):
    """Limite `null` = ilimitado. Enviar só o que muda."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=60)
    max_storage_bytes: int | None = Field(default=None, ge=0)
    max_lights_per_stack: int | None = Field(default=None, ge=1)
    max_export_px: int | None = Field(default=None, ge=256)
    full_stacks_month: int | None = Field(default=None, ge=0)
    ai_reports_month: int | None = Field(default=None, ge=0)
    retention_days_raw: int | None = Field(default=None, ge=1)
    priority: int | None = Field(default=None, ge=0, le=9)


class AIProviderOut(BaseModel):
    provider: ProviderName
    label: str
    has_key: bool
    key_last4: str | None
    enabled: bool
    paid_tier_confirmed: bool
    monthly_budget_usd: float | None
    month_cost_usd: float
    available_models: list[dict]
    last_test_at: datetime | None
    last_test_ok: bool | None
    last_test_message: str | None
    blocker: str | None
    tier: str | None = None   # "free" quando o provedor respondeu com a cota gratuita


class AIProviderUpdate(BaseModel):
    """`api_key` é só de escrita: enviada uma vez, guardada criptografada, nunca devolvida. Vazio/ausente = mantém."""

    model_config = ConfigDict(extra="forbid")

    api_key: str | None = Field(default=None, min_length=10, max_length=300)
    remove_key: bool = False
    enabled: bool | None = None
    paid_tier_confirmed: bool | None = None
    monthly_budget_usd: float | None = Field(default=None, ge=0)
    clear_budget: bool = False


class RoutingRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: TaskName
    plan_code: str
    provider: ProviderName
    model: str = Field(min_length=2, max_length=120)
    fallback_provider: ProviderName | None = None
    fallback_model: str | None = Field(default=None, max_length=120)
    max_output_tokens: int = Field(default=1200, ge=64, le=8192)
    temperature: float = Field(default=0.3, ge=0, le=1)


class AIGeneralIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_enabled: bool | None = None
    # modelo -> {"input": US$ por milhão de tokens, "output": US$ por milhão}
    prices: dict[str, dict[Literal["input", "output"], float]] | None = None
