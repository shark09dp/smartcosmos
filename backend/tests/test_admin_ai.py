"""Provedores de IA: chave só de escrita e criptografada, teste de conexão, modo comercial, roteamento, reserva e teto."""
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from src.core import crypto
from src.core.config import settings
from src.models import AIProvider, AIUsageLog, AuditLog
from src.services.ai import router as ai_router
from src.services.ai.base import AIProviderError, GenerationResult, ModelInfo

KEY = "AIzaSy-chave-de-teste-1234567890-ABCD"


class FakeProvider:
    def __init__(self, name, key, fail=False):
        self.name, self.key, self.fail = name, key, fail

    async def list_models(self):
        if self.fail:
            raise AIProviderError("Gemini recusou a chave ou a requisição (401).")
        return [ModelInfo(id=f"{self.name}-modelo-a", label="A"), ModelInfo(id=f"{self.name}-modelo-b", label="B")]

    async def generate(self, *, model, system, prompt, max_output_tokens, temperature):
        if self.fail:
            raise AIProviderError("falhou")
        return GenerationResult(text=f"resposta de {self.name}", model=model, tokens_in=1000, tokens_out=500)


@pytest.fixture(autouse=True)
def _crypto(monkeypatch):
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", Fernet.generate_key().decode())


@pytest.fixture
def fake(monkeypatch):
    failing: set[str] = set()
    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: FakeProvider(name, key, fail=name in failing))
    return failing


async def _set_key(world, provider="gemini", **extra):
    return await world.client.put(f"/admin/ai/providers/{provider}", json={"api_key": KEY, **extra}, headers=world.hadmin)


async def test_chave_nunca_volta_e_fica_criptografada(world):
    r = await _set_key(world)
    assert r.status_code == 200, r.text
    assert KEY not in r.text and r.json()["key_last4"] == "ABCD" and r.json()["has_key"]
    overview = await world.client.get("/admin/ai", headers=world.hadmin)
    assert KEY not in overview.text
    row = await world.db.scalar(select(AIProvider).where(AIProvider.provider == "gemini"))
    assert KEY not in row.api_key_encrypted and crypto.decrypt(row.api_key_encrypted) == KEY
    logs = (await world.db.execute(select(AuditLog).where(AuditLog.action == "admin.ai_provider_update"))).scalars().all()
    assert logs and all(KEY not in str(log.details) for log in logs)


async def test_sem_chave_de_criptografia_recusa(world, monkeypatch):
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", "")
    r = await _set_key(world)
    assert r.status_code == 409


async def test_nao_liga_sem_chave(world):
    r = await world.client.put("/admin/ai/providers/anthropic", json={"enabled": True}, headers=world.hadmin)
    assert r.status_code == 409


async def test_testar_conexao_lista_modelos(world, fake):
    await _set_key(world)
    r = await world.client.post("/admin/ai/providers/gemini/test", headers=world.hadmin)
    body = r.json()
    assert body["last_test_ok"] is True and [m["id"] for m in body["available_models"]] == ["gemini-modelo-a", "gemini-modelo-b"]
    fake.add("gemini")
    r = await world.client.post("/admin/ai/providers/gemini/test", headers=world.hadmin)
    assert r.json()["last_test_ok"] is False and "401" in r.json()["last_test_message"]


async def test_gemini_em_modo_comercial_exige_plano_pago(world, monkeypatch):
    await _set_key(world)
    monkeypatch.setattr(settings, "LICENSE_MODE", "commercial")
    r = await world.client.put("/admin/ai/providers/gemini", json={"enabled": True}, headers=world.hadmin)
    assert r.status_code == 409
    r = await world.client.put("/admin/ai/providers/gemini", json={"enabled": True, "paid_tier_confirmed": True}, headers=world.hadmin)
    assert r.status_code == 200 and r.json()["blocker"] is None


async def _route(world, **kw):
    row = {"task": "copilot_report", "plan_code": "free", "provider": "gemini", "model": "gemini-modelo-a"}
    row.update(kw)
    r = await world.client.put("/admin/ai/routing", json=[row], headers=world.hadmin)
    assert r.status_code == 200, r.text


async def test_roteamento_reserva_e_registro_de_uso(world, fake):
    await _set_key(world, enabled=True)
    await _set_key(world, provider="anthropic", enabled=True)
    await _route(world, fallback_provider="anthropic", fallback_model="claude-modelo")
    res = await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")
    assert res.text == "resposta de gemini"
    fake.add("gemini")
    res = await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")
    assert res.text == "resposta de anthropic"
    statuses = [(log.provider, log.status) for log in (await world.db.execute(select(AIUsageLog).where(AIUsageLog.user_id == world.a.id))).scalars()]
    assert ("gemini", "ok") in statuses and ("gemini", "error") in statuses and ("anthropic", "ok") in statuses


async def test_interruptor_geral_e_teto_de_gasto(world, fake):
    await _set_key(world, enabled=True, monthly_budget_usd=0.01)
    await _route(world)
    await world.client.put("/admin/ai/general", json={"prices": {"gemini-modelo-a": {"input": 10.0, "output": 20.0}}}, headers=world.hadmin)
    await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")  # custo 0,02 > teto 0,01
    with pytest.raises(ai_router.AIUnavailable, match="teto"):
        await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")
    await world.client.put("/admin/ai/general", json={"ai_enabled": False}, headers=world.hadmin)
    with pytest.raises(ai_router.AIUnavailable, match="desligado"):
        await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")


async def test_sem_rota_para_o_plano(world, fake):
    with pytest.raises(ai_router.AIUnavailable, match="Nenhum provedor"):
        await ai_router.generate_for_task(world.db, world.b, "frame_tips", system="s", prompt="p")
