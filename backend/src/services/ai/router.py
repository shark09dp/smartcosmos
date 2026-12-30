"""Roteamento de IA: tarefa + plano do usuário -> provedor/modelo, com reserva (fallback), teto de gasto e registro de uso.

Regras (docs/DECISOES.md D-002, D-006 e D-012):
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
from .base import AIProviderError, GenerationResult, ImageResult, LLMProvider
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


# US$ por imagem gerada (1K, 2K, 4K), da tabela pública do Google em 2026-12-30. Vale para o teto mensal funcionar mesmo
# sem o admin cadastrar preço.
IMAGE_PRICES = {
    "gemini-nano-banana-3": (0.0336, 0.0504, 0.113), "gemini-nano-banana-2.1": (0.0336, 0.0504, 0.113), "gemini-3-pro-image": (0.134, 0.134, 0.24),
    "gemini-3.1-flash-image": (0.067, 0.101, 0.151), "gemini-3.1-flash-lite-image": (0.0336, 0.0336, 0.0336),
}
IMAGE_SIZES = ("1K", "2K", "4K")


def image_cost(model: str, image_size: str) -> float:
    prices = IMAGE_PRICES.get(model, max(IMAGE_PRICES.values()))   # modelo desconhecido: conta pelo mais caro
    return prices[IMAGE_SIZES.index(image_size)]


async def _route(db: AsyncSession, user: "models.User", task: str) -> AITaskRouting:
    if not await get_setting(db, "ai_enabled", True):
        raise AIUnavailable("O Copiloto de IA está desligado pelo administrador.")
    route = await db.scalar(select(AITaskRouting).where(AITaskRouting.task == task, AITaskRouting.plan_id == user.plan_id))
    if route is None:
        raise AIUnavailable("Nenhum provedor de IA configurado para esta tarefa no seu plano.")
    return route


async def _attempt(db: AsyncSession, user: "models.User", route: AITaskRouting, call, cost_of):
    """Tenta o principal e depois a reserva. `call(client, model)` faz a chamada; `cost_of(result, model)` estima o custo."""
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
            result = await call(client, model)
        except AIProviderError as exc:
            await _log(db, user.id, route.task, provider, model, 0, 0, 0.0, started, "error")
            last_error, busy = str(exc), busy or exc.kind == "busy"
            continue
        await _log(db, user.id, route.task, provider, model, result.tokens_in, getattr(result, "tokens_out", 0), await cost_of(result, model), started, "ok")
        return result
    error = AIUnavailable(last_error)
    error.busy = busy
    raise error


async def generate_for_task(
    db: AsyncSession, user: "models.User", task: str, *, system: str, prompt: str, images: list[bytes] | None = None, schema: dict | None = None
) -> GenerationResult:
    """Chama a IA para uma tarefa, tentando o principal e depois a reserva. Registra o uso (sucesso ou erro)."""
    route = await _route(db, user, task)
    extra = {k: v for k, v in (("images", images), ("schema", schema)) if v}

    async def call(client, model):
        return await client.generate(model=model, system=system, prompt=prompt, max_output_tokens=route.max_output_tokens,
                                     temperature=float(route.temperature), **extra)

    async def cost(res, model):
        return await estimate_cost(db, model, res.tokens_in, res.tokens_out)

    return await _attempt(db, user, route, call, cost)


async def generate_image_for_task(
    db: AsyncSession, user: "models.User", task: str, *, prompt: str, images: list[bytes], aspect_ratio: str | None = None, image_size: str = "1K"
) -> ImageResult:
    """Gera ou edita uma imagem. Modelos de imagem não existem no plano gratuito do Gemini."""
    reason = await image_blocker(db, user)
    if reason:
        raise AIUnavailable(reason)
    route = await _route(db, user, task)

    async def call(client, model):
        return await client.generate_image(model=model, prompt=prompt, images=images, aspect_ratio=aspect_ratio, image_size=image_size)

    async def cost(res, model):
        return image_cost(model, image_size) + await estimate_cost(db, model, res.tokens_in, 0)

    return await _attempt(db, user, route, call, cost)


async def image_blocker(db: AsyncSession, user: "models.User") -> str | None:
    """Por que a geração de imagem não está disponível para esta pessoa (None = disponível)."""
    try:
        route = await _route(db, user, "creative_image")
    except AIUnavailable as exc:
        if await get_setting(db, "ai_tier_gemini", None) == "free":
            return "A chave do Gemini é gratuita, e os modelos de imagem só existem no plano pago."
        return str(exc)
    if route.provider == "gemini" and await get_setting(db, "ai_tier_gemini", None) == "free":
        return "A chave do Gemini é gratuita, e os modelos de imagem só existem no plano pago."
    reason = provider_blocker(await system_provider(db, route.provider))
    return f"{PROVIDER_LABELS.get(route.provider, route.provider)}: {reason}." if reason else None


async def _log(db, user_id: uuid.UUID, task, provider, model, t_in, t_out, cost, started, status) -> None:
    db.add(
        AIUsageLog(
            user_id=user_id, task=task, provider=provider, model=model, tokens_in=t_in, tokens_out=t_out,
            cost_estimate_usd=cost, latency_ms=int((time.perf_counter() - started) * 1000), status=status,
        )
    )
    await db.flush()
