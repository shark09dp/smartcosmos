"""Roteamento de IA: tarefa + plano do usuário -> provedor/modelo, com reserva (fallback), teto de gasto e registro de uso.

Regras (docs/DECISOES.md D-002 e D-006):
- Uma chave por provedor, do sistema (tenant_id nulo). Nunca chave por usuário.
- Interruptor geral `ai_enabled` (app_settings) e provedor `enabled`.
- Em LICENSE_MODE=commercial o Gemini só roda com `paid_tier_confirmed` (BL-002).
- Teto mensal por provedor: com o gasto estimado do mês no teto, o provedor é pulado.
- Preço por modelo (US$ por milhão de tokens) fica em app_settings `ai_prices`; sem preço, o custo é registrado como 0.
"""
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ... import models
from ...core import crypto, license_mode
from ...models.ai import AIProvider, AITaskRouting, AIUsageLog, AppSetting
from .anthropic_provider import AnthropicProvider
from .base import AIProviderError, GenerationResult, LLMProvider
from .gemini_provider import GeminiProvider

PROVIDER_LABELS = {"gemini": "Google Gemini", "anthropic": "Anthropic Claude"}


class AIUnavailable(RuntimeError):
    """Nenhum provedor pode atender agora (desligado, sem chave, sem rota ou teto atingido). Mensagem segura para a tela."""
    busy = False   # True: só sobrecarga passageira; vale tentar de novo


def build_provider(name: str, api_key: str) -> LLMProvider:
    """Fábrica dos adaptadores (os testes a substituem por um provedor falso)."""
    if name == "gemini":
        return GeminiProvider(api_key)
    if name == "anthropic":
        return AnthropicProvider(api_key)
    raise ValueError(f"provedor desconhecido: {name}")


async def get_setting(db: AsyncSession, key: str, default):
    row = await db.get(AppSetting, key)
    return row.value.get("v", default) if row else default


async def set_setting(db: AsyncSession, key: str, value) -> None:
    row = await db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value={"v": value}))
    else:
        row.value = {"v": value}


async def system_provider(db: AsyncSession, name: str) -> AIProvider | None:
    return await db.scalar(select(AIProvider).where(AIProvider.provider == name, AIProvider.tenant_id.is_(None)))


def provider_blocker(row: AIProvider | None) -> str | None:
    """Motivo pelo qual o provedor não pode ser usado (None = pode)."""
    if row is None or not row.api_key_encrypted:
        return "sem chave cadastrada"
    if not row.enabled:
        return "desligado no admin"
    if row.provider == "gemini" and license_mode.mode() == "commercial" and not row.paid_tier_confirmed:
        return "Gemini sem plano pago confirmado (obrigatório em modo comercial)"
    return None


def month_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def month_cost(db: AsyncSession, provider: str) -> float:
    total = await db.scalar(
        select(func.coalesce(func.sum(AIUsageLog.cost_estimate_usd), 0)).where(
            AIUsageLog.provider == provider, AIUsageLog.created_at >= month_start()
        )
    )
    return float(total or 0)


async def estimate_cost(db: AsyncSession, model: str, tokens_in: int, tokens_out: int) -> float:
    prices: dict = await get_setting(db, "ai_prices", {})
    p = prices.get(model)
    if not p:
        return 0.0
    return (tokens_in * float(p.get("input", 0)) + tokens_out * float(p.get("output", 0))) / 1_000_000


async def _client_for(db: AsyncSession, provider: str) -> LLMProvider:
    row = await system_provider(db, provider)
    reason = provider_blocker(row)
    if reason:
        raise AIUnavailable(f"{PROVIDER_LABELS.get(provider, provider)}: {reason}.")
    if row.monthly_budget_usd is not None and await month_cost(db, provider) >= float(row.monthly_budget_usd):
        raise AIUnavailable(f"{PROVIDER_LABELS.get(provider, provider)}: teto de gasto do mês atingido.")
    return build_provider(provider, crypto.decrypt(row.api_key_encrypted))


async def generate_for_task(
    db: AsyncSession, user: "models.User", task: str, *, system: str, prompt: str
) -> GenerationResult:
    """Chama a IA para uma tarefa, tentando o principal e depois a reserva. Registra o uso (sucesso ou erro)."""
    if not await get_setting(db, "ai_enabled", True):
        raise AIUnavailable("O Copiloto de IA está desligado pelo administrador.")
    route = await db.scalar(select(AITaskRouting).where(AITaskRouting.task == task, AITaskRouting.plan_id == user.plan_id))
    if route is None:
        raise AIUnavailable("Nenhum provedor de IA configurado para esta tarefa no seu plano.")
    attempts = [(route.provider, route.model)]
    if route.fallback_provider and route.fallback_model:
        attempts.append((route.fallback_provider, route.fallback_model))

    last_error, busy = "Nenhum provedor disponível.", False
    for provider, model in attempts:
        try:
            client = await _client_for(db, provider)
        except AIUnavailable as exc:
            last_error = str(exc)
            continue
        started = time.perf_counter()
        try:
            result = await client.generate(
                model=model, system=system, prompt=prompt,
                max_output_tokens=route.max_output_tokens, temperature=float(route.temperature),
            )
        except AIProviderError as exc:
            await _log(db, user.id, task, provider, model, 0, 0, 0.0, started, "error")
            last_error, busy = str(exc), busy or exc.kind == "busy"
            continue
        cost = await estimate_cost(db, model, result.tokens_in, result.tokens_out)
        await _log(db, user.id, task, provider, model, result.tokens_in, result.tokens_out, cost, started, "ok")
        return result
    error = AIUnavailable(last_error)
    error.busy = busy
    raise error


async def _log(db, user_id: uuid.UUID, task, provider, model, t_in, t_out, cost, started, status) -> None:
    db.add(
        AIUsageLog(
            user_id=user_id, task=task, provider=provider, model=model, tokens_in=t_in, tokens_out=t_out,
            cost_estimate_usd=cost, latency_ms=int((time.perf_counter() - started) * 1000), status=status,
        )
    )
    await db.flush()
