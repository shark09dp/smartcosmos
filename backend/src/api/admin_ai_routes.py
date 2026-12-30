"""/admin/ai: chaves dos provedores (só de escrita), teste de conexão, roteamento por tarefa e plano, preços e uso.
A chave nunca aparece em resposta, log ou auditoria: só os 4 últimos caracteres."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import func, select

from ..core import crypto, license_mode
from ..core.auth import DB, SuperAdmin
from ..models.ai import AI_TASKS, AIProvider, AITaskRouting, AIUsageLog
from ..models.plan import Plan
from ..schemas.admin import AIGeneralIn, AIProviderOut, AIProviderUpdate, ProviderName, RoutingRow
from ..services import audit
from ..services.ai import recommend
from ..services.ai import router as ai_router
from ..services.ai.base import AIProviderError

router = APIRouter(prefix="/admin/ai", tags=["admin-ai"])


async def _get_or_create(db, provider: str) -> AIProvider:
    row = await ai_router.system_provider(db, provider)
    if row is None:
        row = AIProvider(provider=provider, label=ai_router.PROVIDER_LABELS[provider], available_models=[])
        db.add(row)
        await db.flush()
    return row


async def _out(db, row: AIProvider) -> AIProviderOut:
    return AIProviderOut(
        provider=row.provider, label=row.label, has_key=bool(row.api_key_encrypted), key_last4=row.key_last4,
        enabled=row.enabled, paid_tier_confirmed=row.paid_tier_confirmed,
        monthly_budget_usd=float(row.monthly_budget_usd) if row.monthly_budget_usd is not None else None,
        month_cost_usd=await ai_router.month_cost(db, row.provider), available_models=row.available_models or [],
        last_test_at=row.last_test_at, last_test_ok=row.last_test_ok, last_test_message=row.last_test_message,
        blocker=ai_router.provider_blocker(row), tier=await ai_router.get_setting(db, f"ai_tier_{row.provider}", None),
    )


@router.get("")
async def overview(admin: SuperAdmin, db: DB):
    providers = [await _out(db, await _get_or_create(db, p)) for p in ai_router.PROVIDER_LABELS]
    await db.commit()
    return {
        "license_mode": license_mode.mode(),
        "crypto_ready": crypto.is_configured(),
        "ai_enabled": await ai_router.get_setting(db, "ai_enabled", True),
        "prices": await ai_router.get_setting(db, "ai_prices", {}),
        "providers": providers,
        "tasks": list(AI_TASKS),
    }


@router.put("/providers/{provider}", response_model=AIProviderOut)
async def update_provider(provider: ProviderName, data: AIProviderUpdate, request: Request, admin: SuperAdmin, db: DB):
    row = await _get_or_create(db, provider)
    changes: dict = {}
    if data.remove_key:
        row.api_key_encrypted, row.key_last4, row.enabled, row.available_models = None, None, False, []
        changes["key"] = "removida"
    elif data.api_key:
        try:
            row.api_key_encrypted = crypto.encrypt(data.api_key.strip())
        except crypto.CryptoNotConfigured as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
        row.key_last4 = crypto.last4(data.api_key.strip())
        row.rotated_at = datetime.now(timezone.utc)
        row.last_test_ok, row.last_test_message, row.available_models = None, None, []
        await ai_router.set_setting(db, f"ai_tier_{provider}", None)
        changes["key"] = f"nova (final {row.key_last4})"
    if data.paid_tier_confirmed is not None:
        row.paid_tier_confirmed = changes["paid_tier_confirmed"] = data.paid_tier_confirmed
    if data.clear_budget:
        row.monthly_budget_usd = None
        changes["monthly_budget_usd"] = None
    elif data.monthly_budget_usd is not None:
        row.monthly_budget_usd = changes["monthly_budget_usd"] = data.monthly_budget_usd
    if data.enabled is not None:
        if data.enabled and not row.api_key_encrypted:
            raise HTTPException(status.HTTP_409_CONFLICT, "Cadastre a chave antes de ligar o provedor.")
        if data.enabled and provider == "gemini" and license_mode.mode() == "commercial" and not row.paid_tier_confirmed:
            raise HTTPException(status.HTTP_409_CONFLICT, "Em modo comercial o Gemini só pode ser ligado com plano pago confirmado (BL-002).")
        row.enabled = changes["enabled"] = data.enabled
    await audit.record(db, "admin.ai_provider_update", actor_id=admin.id, target=f"ai:{provider}", details=changes, request=request)
    await db.commit()
    await db.refresh(row)
    return await _out(db, row)


@router.post("/providers/{provider}/test", response_model=AIProviderOut)
async def test_provider(provider: ProviderName, request: Request, admin: SuperAdmin, db: DB):
    """Lista os modelos com a chave guardada: prova que a chave funciona sem gastar tokens."""
    row = await _get_or_create(db, provider)
    if not row.api_key_encrypted:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cadastre a chave antes de testar.")
    row.last_test_at = datetime.now(timezone.utc)
    try:
        client = ai_router.build_provider(provider, crypto.decrypt(row.api_key_encrypted))
        models = await client.list_models()
        known = {m["id"]: m for m in (row.available_models or [])}
        row.available_models = [{**{k: v for k, v in known.get(m.id, {}).items() if k in ("status", "checked_at")}, "id": m.id, "label": m.label, "kind": m.kind} for m in models]
        row.last_test_ok, row.last_test_message = True, f"Conexão ok: {len(models)} modelos disponíveis."
    except (AIProviderError, crypto.CryptoNotConfigured) as exc:
        row.last_test_ok, row.last_test_message = False, str(exc)[:300]
    await audit.record(db, "admin.ai_provider_test", actor_id=admin.id, target=f"ai:{provider}", details={"ok": row.last_test_ok}, request=request)
    await db.commit()
    await db.refresh(row)
    return await _out(db, row)


async def _probe(db, provider: str) -> tuple[AIProvider, dict]:
    row = await _get_or_create(db, provider)
    if not row.api_key_encrypted:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cadastre a chave antes de testar.")
    try:
        client = ai_router.build_provider(provider, crypto.decrypt(row.api_key_encrypted))
        found = {m.id: m for m in await client.list_models()}
    except (AIProviderError, crypto.CryptoNotConfigured) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    row.available_models = [{"id": k, "label": m.label, "kind": m.kind} for k, m in found.items()]
    res = await recommend.probe(row, client)
    await ai_router.set_setting(db, f"ai_tier_{provider}", res["tier"])
    ok = sum(s == "ok" for s in res["models"].values())
    row.last_test_at = datetime.now(timezone.utc)
    row.last_test_ok, row.last_test_message = True, f"Conexão ok: {sum(m.kind == "text" for m in found.values())} modelos de texto na lista, {ok} de {len(res['models'])} testados responderam."
    return row, res


@router.post("/providers/{provider}/probe", response_model=AIProviderOut)
async def probe_provider(provider: ProviderName, request: Request, admin: SuperAdmin, db: DB):
    """Uma chamada mínima em cada modelo candidato: mostra o que a chave usa de verdade e o plano dela."""
    row, res = await _probe(db, provider)
    await audit.record(db, "admin.ai_provider_probe", actor_id=admin.id, target=f"ai:{provider}", details=res, request=request)
    await db.commit()
    await db.refresh(row)
    return await _out(db, row)


@router.post("/providers/{provider}/recommended")
async def apply_recommended(provider: ProviderName, request: Request, admin: SuperAdmin, db: DB):
    """Testa os modelos, liga o provedor e grava o roteamento recomendado (substitui o atual)."""
    row, _ = await _probe(db, provider)
    try:
        routes = await recommend.apply(db, row)
    except recommend.NothingToRecommend as exc:
        await db.commit()  # guarda a situação dos modelos
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    await audit.record(db, "admin.ai_recommended", actor_id=admin.id, target=f"ai:{provider}", details={"routes": routes}, request=request)
    await db.commit()
    return {"routes": routes}


@router.put("/general")
async def update_general(data: AIGeneralIn, request: Request, admin: SuperAdmin, db: DB):
    changes: dict = {}
    if data.ai_enabled is not None:
        await ai_router.set_setting(db, "ai_enabled", data.ai_enabled)
        changes["ai_enabled"] = data.ai_enabled
    if data.prices is not None:
        await ai_router.set_setting(db, "ai_prices", data.prices)
        changes["prices_models"] = sorted(data.prices)
    await audit.record(db, "admin.ai_general_update", actor_id=admin.id, target="ai:general", details=changes, request=request)
    await db.commit()
    return {"ok": True}


@router.get("/routing")
async def get_routing(admin: SuperAdmin, db: DB):
    rows = (await db.execute(select(AITaskRouting, Plan.code).join(Plan, Plan.id == AITaskRouting.plan_id))).all()
    return [
        RoutingRow(task=r.task, plan_code=code, provider=r.provider, model=r.model, fallback_provider=r.fallback_provider,
                   fallback_model=r.fallback_model, max_output_tokens=r.max_output_tokens, temperature=float(r.temperature))
        for r, code in rows
    ]


@router.put("/routing")
async def put_routing(rows: list[RoutingRow], request: Request, admin: SuperAdmin, db: DB):
    """Grava a tabela inteira de roteamento (upsert por tarefa e plano)."""
    plans = {p.code: p for p in (await db.execute(select(Plan))).scalars()}
    for r in rows:
        plan = plans.get(r.plan_code)
        if plan is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Plano inexistente: {r.plan_code}")
        if bool(r.fallback_provider) != bool(r.fallback_model):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Reserva precisa de provedor e modelo juntos.")
        row = await db.scalar(select(AITaskRouting).where(AITaskRouting.task == r.task, AITaskRouting.plan_id == plan.id))
        values = r.model_dump(exclude={"plan_code", "task"})
        if row is None:
            db.add(AITaskRouting(task=r.task, plan_id=plan.id, **values))
        else:
            for k, v in values.items():
                setattr(row, k, v)
    await audit.record(db, "admin.ai_routing_update", actor_id=admin.id, target="ai:routing", details={"rows": len(rows)}, request=request)
    await db.commit()
    return await get_routing(admin, db)


@router.get("/usage")
async def usage(admin: SuperAdmin, db: DB):
    rows = (
        await db.execute(
            select(AIUsageLog.provider, AIUsageLog.model, AIUsageLog.status, func.count(), func.sum(AIUsageLog.tokens_in),
                   func.sum(AIUsageLog.tokens_out), func.sum(AIUsageLog.cost_estimate_usd))
            .where(AIUsageLog.created_at >= ai_router.month_start())
            .group_by(AIUsageLog.provider, AIUsageLog.model, AIUsageLog.status)
        )
    ).all()
    return [
        {"provider": p, "model": m, "status": s, "calls": c, "tokens_in": int(ti or 0), "tokens_out": int(to or 0), "cost_usd": float(cost or 0)}
        for p, m, s, c, ti, to, cost in rows
    ]
