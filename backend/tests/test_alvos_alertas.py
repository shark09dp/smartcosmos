"""BL-011: alvos personalizados (RA/Dec), lembretes de eventos com avisos no app, faixa do eclipse e Copiloto da noite."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from src.core.config import settings
from src.models import AstroEvent, EventAlert, Notification, ProcessingJob
from src.services import jobs, notifications
from src.services.astro import events as events_calc

LOC = {"name": "Sítio do Fulano", "latitude": -22.9, "longitude": -47.06, "elevation_m": 680, "timezone": "America/Sao_Paulo", "bortle": 4}
ORION = {"name": "Minha nebulosa", "kind": "nebula", "ra_hours": "05 35 17", "dec_deg": "-05 23 28", "size_arcmin": 60}


@pytest.fixture
def queued(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_ROOT", str(tmp_path / "storage"))
    sent: list[tuple[str, tuple]] = []

    async def fake_enqueue(task, *args):
        sent.append((task, tuple(str(a) for a in args)))

    monkeypatch.setattr(jobs, "enqueue", fake_enqueue)
    return sent


async def _event(world, peak: datetime, kind="eclipse_solar", data=None) -> AstroEvent:
    ev = AstroEvent(code=f"teste:{uuid.uuid4().hex[:12]}", year=peak.year, kind=kind, title="Eclipse solar total",
                    summary="Resumo.", peak_at=peak, importance=3, data=data or {"eclipse_type": "total"})
    world.db.add(ev)
    await world.db.flush()
    return ev


async def test_alvo_personalizado_no_planejador_e_isolamento(world):
    r = await world.client.post("/custom-targets", json=ORION, headers=world.ha)
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["key"] == f"custom:{t['id']}" and t["ra_hours"] == pytest.approx(5.588, abs=0.001)
    assert t["dec_deg"] == pytest.approx(-5.391, abs=0.001)
    bad = await world.client.post("/custom-targets", json={**ORION, "ra_hours": "25 00 00"}, headers=world.ha)
    assert bad.status_code == 422

    targets = (await world.client.get("/targets", headers=world.ha)).json()
    assert targets[0]["key"] == t["key"]
    assert all(x["key"] != t["key"] for x in (await world.client.get("/targets", headers=world.hb)).json())

    base = {"date": "2027-01-10", "latitude": -23.5, "longitude": -46.6, "timezone": "America/Sao_Paulo"}
    r = await world.client.post("/planner/night", json={**base, "target_key": t["key"]}, headers=world.ha)
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["target"]["name"] == "Minha nebulosa"
    # alvo de outra pessoa: desconhecido (não revela que existe)
    r = await world.client.post("/planner/night", json={**base, "target_key": t["key"]}, headers=world.hb)
    assert r.status_code == 422
    loc = (await world.client.post("/locations", json=LOC, headers=world.ha)).json()
    ranked = (await world.client.get("/planner/targets", params={"location_id": loc["id"], "date": "2027-01-10"}, headers=world.ha)).json()
    mine = next(x for x in ranked if x["key"] == t["key"])
    assert mine["difficulty"] == "personalizado" and mine["hours_dark"] > 0

    # sessão com o alvo: o plano usa o alvo; outra pessoa não consegue criar sessão com ele
    r = await world.client.post("/sessions", json={"title": "Orion", "night_date": "2027-01-10", "location_id": loc["id"],
                                                   "target_key": t["key"]}, headers=world.ha)
    assert r.status_code == 201 and r.json()["plan"]["night"]["target"]["name"] == "Minha nebulosa"
    r = await world.client.post("/sessions", json={"title": "x", "night_date": "2027-01-10", "target_key": t["key"]}, headers=world.hb)
    assert r.status_code == 422

    assert (await world.client.put(f"/custom-targets/{t['id']}", json={**ORION, "name": "Outro"}, headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/custom-targets/{t['id']}", headers=world.hb)).status_code == 404
    r = await world.client.put(f"/custom-targets/{t['id']}", json={**ORION, "name": "M42 do jeito que eu chamo"}, headers=world.ha)
    assert r.json()["name"] == "M42 do jeito que eu chamo"
    assert (await world.client.delete(f"/custom-targets/{t['id']}", headers=world.ha)).status_code == 204


def test_dica_de_plate_solving_com_alvo_personalizado():
    from types import SimpleNamespace

    from src.api.processing_routes import _hints
    from src.services.astro.night import ResolvedTarget

    key = f"custom:{uuid.uuid4()}"
    custom = ResolvedTarget(key, "Meu alvo", "galaxy", 10.0, 20.0)
    h = _hints(SimpleNamespace(target_key=key, plan={}), None, None, custom)
    assert h["ra_deg"] == pytest.approx(150.0) and h["dec_deg"] == 20.0 and h["target_kind"] == "galaxy"
    # chave de outro alvo personalizado não usa este
    h = _hints(SimpleNamespace(target_key=f"custom:{uuid.uuid4()}", plan={}), None, None, custom)
    assert "ra_deg" not in h


async def test_lembrete_vira_aviso_na_hora_certa(world):
    now = datetime.now(timezone.utc)
    ev = await _event(world, now + timedelta(hours=30), kind="meteor_shower")
    past = await _event(world, now - timedelta(days=2), kind="meteor_shower")

    assert (await world.client.put(f"/events/{past.id}/alert", json={}, headers=world.ha)).status_code == 409
    r = await world.client.put(f"/events/{ev.id}/alert", json={"remind_hours_before": 24}, headers=world.ha)
    assert r.status_code == 200 and r.json()["remind_hours_before"] == 24
    assert [a["event_id"] for a in (await world.client.get("/event-alerts", headers=world.ha)).json()] == [str(ev.id)]
    assert (await world.client.get("/event-alerts", headers=world.hb)).json() == []

    # ainda faltam 30 h: nada; 7 h depois: avisa uma vez só
    assert await notifications.send_due_alerts(world.db, now) == 0
    assert await notifications.send_due_alerts(world.db, now + timedelta(hours=7)) == 1
    assert await notifications.send_due_alerts(world.db, now + timedelta(hours=8)) == 0
    await world.db.flush()

    body = (await world.client.get("/notifications", headers=world.ha)).json()
    assert body["unread"] == 1 and body["items"][0]["kind"] == "event_alert"
    assert body["items"][0]["link"] == f"/calendario?evento={ev.id}"
    assert (await world.client.get("/notifications", headers=world.hb)).json() == {"items": [], "unread": 0}
    nid = body["items"][0]["id"]
    assert (await world.client.post(f"/notifications/{nid}/read", headers=world.hb)).status_code == 404
    assert (await world.client.post(f"/notifications/{nid}/read", headers=world.ha)).json()["read_at"]
    assert (await world.client.get("/notifications", headers=world.ha)).json()["unread"] == 0

    # trocar a antecedência reabre o lembrete
    await world.client.put(f"/events/{ev.id}/alert", json={"remind_hours_before": 2}, headers=world.ha)
    alert = await world.db.scalar(select(EventAlert).where(EventAlert.event_id == ev.id))
    assert alert.notified_at is None
    assert (await world.client.delete(f"/events/{ev.id}/alert", headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/events/{ev.id}/alert", headers=world.ha)).status_code == 204
    assert (await world.client.delete(f"/notifications/{nid}", headers=world.ha)).status_code == 204
    assert await world.db.scalar(select(Notification).where(Notification.user_id == world.a.id)) is None


def test_faixa_do_eclipse_de_2026():
    """Eclipse total de 12/08/2026: começa na Sibéria, passa pela Islândia e termina na Espanha; ~294 km de largura."""
    p = events_calc.solar_eclipse_path(datetime(2026, 8, 12, 17, 46, tzinfo=timezone.utc))
    assert 280 < p["width_km"] < 310
    lat0, lon0 = p["central"][0][:2]
    lat1, lon1 = p["central"][-1][:2]
    assert lat0 > 70 and 90 < lon0 < 140  # norte da Sibéria
    assert 38 < lat1 < 42 and -2 < lon1 < 4  # leste da Espanha
    assert any(63 < c[0] < 67 and -25 < c[1] < -20 for c in p["central"])  # Islândia
    assert p["north"] and p["south"]


async def test_rota_da_faixa(world):
    ev = await _event(world, datetime(2026, 8, 12, 17, 46, tzinfo=timezone.utc))
    r = await world.client.get(f"/events/{ev.id}/path", headers=world.ha)
    assert r.status_code == 200 and r.json()["eclipse_type"] == "total" and len(r.json()["central"]) > 50
    partial = await _event(world, datetime(2027, 1, 1, tzinfo=timezone.utc), data={"eclipse_type": "partial"})
    assert (await world.client.get(f"/events/{partial.id}/path", headers=world.ha)).json()["central"] == []
    other = await _event(world, datetime(2027, 1, 1, tzinfo=timezone.utc), kind="meteor_shower")
    assert (await world.client.get(f"/events/{other.id}/path", headers=world.ha)).status_code == 409


async def test_copiloto_da_noite_sem_coordenadas(world, queued):
    loc = (await world.client.post("/locations", json=LOC, headers=world.ha)).json()
    s = (await world.client.post("/sessions", json={"title": "Via Láctea", "night_date": "2027-05-08", "location_id": loc["id"],
                                                    "target_key": "milky-way-core"}, headers=world.ha)).json()
    assert (await world.client.get(f"/sessions/{s['id']}/night-copilot", headers=world.ha)).json() is None
    r = await world.client.post(f"/sessions/{s['id']}/night-copilot", headers=world.ha)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["kind"] == "night_copilot" and job["params"]["ai_task"] == "session_advice"
    prompt = job["params"]["prompt"]
    assert "Sítio do Fulano" not in prompt and "-22.9" not in prompt and "-47.06" not in prompt
    assert "Bortle 4" in prompt and "Núcleo da Via Láctea" in prompt
    assert queued[-1] == ("night_copilot", (job["id"],))
    # já escrevendo: 409; de outra pessoa: 404
    assert (await world.client.post(f"/sessions/{s['id']}/night-copilot", headers=world.ha)).status_code == 409
    assert (await world.client.post(f"/sessions/{s['id']}/night-copilot", headers=world.hb)).status_code == 404
    assert (await world.client.get(f"/sessions/{s['id']}/night-copilot", headers=world.ha)).json()["id"] == job["id"]
    # sessão só para processar fotos (sem plano da noite): 409
    s2 = (await world.client.post("/sessions", json={"title": "Fotos", "night_date": "2027-05-08"}, headers=world.ha)).json()
    assert (await world.client.post(f"/sessions/{s2['id']}/night-copilot", headers=world.ha)).status_code == 409
    j = await world.db.get(ProcessingJob, uuid.UUID(job["id"]))
    assert j.reservations.get("ai_reports")


async def test_ficha_de_campo_em_pdf(world):
    loc = (await world.client.post("/locations", json=LOC, headers=world.ha)).json()
    s = (await world.client.post("/sessions", json={"title": "Via Láctea no sítio", "night_date": "2027-05-08", "location_id": loc["id"],
                                                    "target_key": "milky-way-core", "notes": "Levar casaco & café"}, headers=world.ha)).json()
    r = await world.client.get(f"/sessions/{s['id']}/field-sheet.pdf", headers=world.ha)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and len(r.content) > 3000
    assert 'filename="ficha-2027-05-08.pdf"' in r.headers["content-disposition"]
    assert (await world.client.get(f"/sessions/{s['id']}/field-sheet.pdf", headers=world.hb)).status_code == 404
    s2 = (await world.client.post("/sessions", json={"title": "Fotos", "night_date": "2027-05-08"}, headers=world.ha)).json()
    assert (await world.client.get(f"/sessions/{s2['id']}/field-sheet.pdf", headers=world.ha)).status_code == 409
