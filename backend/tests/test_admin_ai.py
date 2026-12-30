"""Provedores de IA: chave só de escrita e criptografada, teste de conexão, modo comercial, roteamento, reserva e teto."""
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import delete, select

from src.core import crypto
from src.core.config import settings
from src.models import AIProvider, AITaskRouting, AIUsageLog, AuditLog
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


@pytest.fixture(autouse=True)
async def _sem_config_real(world):
    """O banco de desenvolvimento pode ter IA configurada de verdade: aqui ela some (a transação do teste é desfeita)."""
    await world.db.execute(delete(AITaskRouting))
    await world.db.execute(delete(AIProvider))
    await world.db.flush()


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


async def test_configuracao_recomendada_usa_so_modelos_que_respondem(world, monkeypatch):
    status = {"gemini-3.8-flash": "busy", "gemini-4-neon": "no_quota"}

    class Gemini(FakeProvider):
        async def list_models(self):
            return [ModelInfo(id=m, label=m) for m in ("gemini-helium", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-4-neon")]

        async def generate(self, *, model, **kw):
            if model in status:
                raise AIProviderError("não", status[model], free_tier=status[model] == "no_quota")
            return await super().generate(model=model, **kw)

    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: Gemini(name, key))
    await _set_key(world)
    r = await world.client.post("/admin/ai/providers/gemini/probe", headers=world.hadmin)
    assert r.status_code == 200, r.text
    assert r.json()["tier"] == "free" and not r.json()["enabled"]
    found = {m["id"]: m.get("status") for m in r.json()["available_models"]}
    assert found["gemini-helium"] == "ok" and found["gemini-3.8-flash"] == "busy" and found["gemini-4-neon"] == "no_quota"
    r = await world.client.post("/admin/ai/providers/gemini/recommended", headers=world.hadmin)
    assert r.status_code == 200, r.text
    rows = (await world.client.get("/admin/ai/routing", headers=world.hadmin)).json()
    rich = [x for x in rows if x["task"] == "treatment_advice"]
    simple = [x for x in rows if x["task"] == "help_answer"]
    assert rich and all((x["model"], x["fallback_model"]) == ("gemini-helium", "gemini-3.5-flash-lite") for x in rich)
    assert simple and all((x["model"], x["fallback_model"]) == ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite") for x in simple)
    assert (await world.client.post("/admin/ai/providers/gemini/recommended", headers=world.ha)).status_code == 403


async def test_recomendada_sem_modelo_respondendo_nao_liga(world, monkeypatch):
    class Busy(FakeProvider):
        async def list_models(self):
            return [ModelInfo(id="gemini-helium", label="x")]

        async def generate(self, **kw):
            raise AIProviderError("ocupado", "busy")

    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: Busy(name, key))
    await _set_key(world)
    assert (await world.client.post("/admin/ai/providers/gemini/recommended", headers=world.hadmin)).status_code == 409
    assert (await world.client.get("/admin/ai", headers=world.hadmin)).json()["providers"][0]["enabled"] is False


async def test_sobrecarga_e_marcada_para_tentar_de_novo(world, monkeypatch):
    class Busy(FakeProvider):
        async def generate(self, **kw):
            raise AIProviderError("ocupado", "busy")

    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: Busy(name, key))
    await _set_key(world, enabled=True)
    row = {"task": "copilot_report", "plan_code": "free", "provider": "gemini", "model": "modelo-a", "max_output_tokens": 500, "temperature": 0.3}
    r = await world.client.put("/admin/ai/routing", json=[row], headers=world.hadmin)
    assert r.status_code == 200, r.text
    with pytest.raises(ai_router.AIUnavailable) as err:
        await ai_router.generate_for_task(world.db, world.a, "copilot_report", system="s", prompt="p")
    assert err.value.busy


def test_preferido_ocupado_continua_com_reserva_que_responde():
    from src.services.ai.recommend import _pick

    assert _pick(["a", "b", "c"], {"a": "busy", "b": "ok", "c": "ok"}) == ["a", "b"]
    assert _pick(["a", "b", "c"], {"a": "no_quota", "b": "busy", "c": "ok"}) == ["c"]
    assert _pick(["a", "b"], {"a": "busy", "b": "busy"}) == []


def test_gemini_filtra_modelos_e_traduz_erros():
    from types import SimpleNamespace

    from src.services.ai import gemini_provider as gp

    assert gp.is_text_model("gemini-helium") and gp.is_text_model("gemma-4-31b-it")
    assert not any(gp.is_text_model(m) for m in ("gemini-nano-banana-3", "gemini-3-pro-image", "lyria-4", "gemini-3.8-flash-tts"))
    err = gp._translate(SimpleNamespace(code=429, details={"quotaId": "GenerateRequestsPerDay-FreeTier"}))
    assert err.kind == "no_quota" and err.free_tier and "gratuito" in str(err)
    assert gp._translate(SimpleNamespace(code=503, details={})).kind == "busy"
