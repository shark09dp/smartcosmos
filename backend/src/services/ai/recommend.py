"""Quais modelos a chave realmente usa, e a configuração recomendada.

Listar modelos não basta: a lista do Gemini traz modelos sem cota no plano gratuito ou fechados para contas novas. O teste
faz UMA chamada mínima ("responda ok") nos candidatos e guarda a situação de cada um em `ai_providers.available_models`.
"""
import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.ai import AI_TASKS, AIProvider, AITaskRouting
from ...models.plan import Plan
from . import router
from .base import AIProviderError

# Ordem de preferência. "rich": textos longos e explicações; "simple": respostas curtas. Revisada em 2026-12-30.
PREFERRED = {
    "gemini": {
        "rich": ["gemini-helium", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.1-flash-lite"],
        "simple": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-helium"],
        "image": ["gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3.1-flash-lite-image"],
    },
    "anthropic": {
        "rich": ["claude-sonnet-5-6", "claude-haiku-5-5"],
        "simple": ["claude-haiku-5-5", "claude-sonnet-5-6"],
    },
}
TASK_CLASS = {"copilot_report": "rich", "treatment_advice": "rich", "session_advice": "simple", "frame_tips": "simple", "help_answer": "simple",
              "photo_review": "rich", "creative_image": "image"}
MAX_TOKENS = {"rich": 1600, "simple": 1000, "image": 1000}
PROBE_TIMEOUT_S = 25


class NothingToRecommend(RuntimeError):
    pass


def candidates(provider: str, models: list[dict]) -> list[str]:
    ids = [m["id"] for m in models]
    wanted = list(dict.fromkeys(m for cls, group in PREFERRED.get(provider, {}).items() if cls != "image" for m in group))
    return [m for m in wanted if m in ids]


async def probe(row: AIProvider, client) -> dict:
    """Testa os candidatos em paralelo e grava a situação. Devolve {model: status}."""
    models = [dict(m) for m in (row.available_models or [])]
    now = datetime.now(timezone.utc).isoformat()
    free = False

    async def one(model: str) -> tuple[str, str]:
        nonlocal free
        try:
            await asyncio.wait_for(client.generate(model=model, system="Responda só: ok", prompt="ok?", max_output_tokens=64, temperature=0), PROBE_TIMEOUT_S)
            return model, "ok"
        except AIProviderError as exc:
            free = free or exc.free_tier
            return model, exc.kind
        except TimeoutError:
            return model, "busy"

    result = dict(await asyncio.gather(*(one(m) for m in candidates(row.provider, models))))
    if row.provider == "gemini" and not free:
        # Modelo só do plano pago: a recusa com "FreeTier" identifica o plano da chave.
        paid_only = next((m["id"] for m in models if m["id"] in ("gemini-4-neon", "gemini-4-carbon", "gemini-pro-latest")), None)
        if paid_only:
            model, status = await one(paid_only)
            result[model] = status
    for m in models:
        if m.get("kind") == "image":   # não é testado: cada chamada gera uma imagem e é cobrada
            m["status"], m["checked_at"] = "no_quota" if free else "untested", now
        if m["id"] in result:
            m["status"], m["checked_at"] = result[m["id"]], now
    row.available_models = models
    return {"models": result, "tier": "free" if free else None}


def _pick(order: list[str], situation: dict) -> list[str]:
    """[principal, reserva]. O preferido pode estar só ocupado agora (é passageiro), desde que a reserva tenha respondido."""
    ok = [m for m in order if situation.get(m) == "ok"]
    if ok and situation.get(order[0]) == "busy":
        return [order[0], ok[0]]
    return ok[:2]


async def apply(db: AsyncSession, row: AIProvider) -> list[dict]:
    """Liga o provedor e grava o roteamento de todas as tarefas e planos com os modelos que responderam."""
    situation = {m["id"]: m.get("status") for m in (row.available_models or [])}
    pref = PREFERRED.get(row.provider, {})
    picks = {cls: _pick(order, situation) for cls, order in pref.items() if cls != "image"}
    if not picks or not all(picks.values()):
        raise NothingToRecommend("Nenhum modelo recomendado respondeu agora. Teste os modelos de novo em alguns minutos.")
    images = [m for m in pref.get("image", []) if situation.get(m) == "untested"][:2]   # só com chave paga
    row.enabled = True
    blocker = router.provider_blocker(row)
    if blocker:
        row.enabled = False
        raise NothingToRecommend(f"Não dá para ligar o provedor: {blocker}.")
    plans = (await db.execute(select(Plan))).scalars().all()
    current = {(r.task, r.plan_id): r for r in (await db.execute(select(AITaskRouting))).scalars()}
    picks["image"] = images
    tasks = [t for t in AI_TASKS if picks.get(TASK_CLASS[t])]
    for task in tasks:
        cls = TASK_CLASS[task]
        main, reserve = (picks[cls] + [None])[:2]
        for plan in plans:
            values = {"provider": row.provider, "model": main, "fallback_provider": row.provider if reserve else None, "fallback_model": reserve,
                      "max_output_tokens": MAX_TOKENS[cls], "temperature": 0.3}
            r = current.get((task, plan.id))
            if r is None:
                db.add(AITaskRouting(task=task, plan_id=plan.id, **values))
            else:
                for k, v in values.items():
                    setattr(r, k, v)
    await db.flush()
    return [{"task": t, "model": picks[TASK_CLASS[t]][0], "fallback": (picks[TASK_CLASS[t]] + [None])[1]} for t in tasks]
