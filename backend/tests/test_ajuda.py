"""BL-007: métricas da ajuda e "Pergunte ao manual" (IA só com os trechos dos guias, cota de IA, marcado como IA)."""
from sqlalchemy import select

from src.api import help_routes
from src.models import HelpGuideView, QuotaReservation
from src.services.ai.base import GenerationResult
from src.services.ai.router import AIUnavailable

GUIDE = {"id": "processar/tratamento-auto-cosmos", "title": "Tratamento", "text": "Para tirar o gradiente, use Extração de gradiente."}


async def test_registra_abertura_de_guia_e_admin_ve_o_ranking(world):
    for _ in range(2):
        r = await world.client.post("/help/views", json={"guide_id": "core/primeiros-passos"}, headers=world.ha)
        assert r.status_code == 204
    await world.client.post("/help/views", json={"guide_id": "core/primeiros-passos", "source": "tour"}, headers=world.hb)
    assert (await world.client.post("/help/views", json={"guide_id": "../etc"}, headers=world.ha)).status_code == 422
    assert (await world.client.get("/admin/help-stats", headers=world.ha)).status_code == 403
    stats = (await world.client.get("/admin/help-stats", headers=world.hadmin)).json()
    item = next(i for i in stats["items"] if i["guide_id"] == "core/primeiros-passos")
    assert item["views"] >= 3 and item["users"] >= 2


async def test_pergunte_ao_manual_usa_so_os_trechos(world, monkeypatch):
    seen = {}

    async def fake(db, user, task, *, system, prompt):
        seen.update(task=task, system=system, prompt=prompt)
        return GenerationResult(text=" Use a Extração de gradiente.\nGuias usados: Tratamento ", model="fake-1")

    monkeypatch.setattr(help_routes, "generate_for_task", fake)
    r = await world.client.post("/help/ask", json={"question": "Como tiro o gradiente?", "guides": [GUIDE]}, headers=world.ha)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ai_generated"] is True and body["text"].startswith("Use a") and body["model"] == "fake-1"
    assert seen["task"] == "help_answer" and "SOMENTE" in seen["system"]
    assert "Como tiro o gradiente?" in seen["prompt"] and "Extração de gradiente" in seen["prompt"]
    # reserva efetivada (nenhuma pendurada) e abertura registrada como "ask"
    assert await world.db.scalar(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id)) is None
    v = await world.db.scalar(select(HelpGuideView).where(HelpGuideView.user_id == world.a.id))
    assert v.source == "ask"


async def test_pergunte_ao_manual_sem_provedor_libera_a_cota(world, monkeypatch):
    async def off(*_a, **_k):
        raise AIUnavailable("Nenhum provedor de IA configurado para esta tarefa no seu plano.")

    monkeypatch.setattr(help_routes, "generate_for_task", off)
    r = await world.client.post("/help/ask", json={"question": "Como tiro o gradiente?", "guides": [GUIDE]}, headers=world.ha)
    assert r.status_code == 503 and "provedor" in r.json()["detail"]
    assert await world.db.scalar(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id)) is None
    too_many = {"question": "x?" * 2, "guides": [GUIDE] * 5}
    assert (await world.client.post("/help/ask", json=too_many, headers=world.ha)).status_code == 422
