"""Rotas da Fase 2: locais, cidades, calendário, planejador, sessões e previsão do tempo."""
import io
import zipfile
from datetime import datetime, timezone

import pytest
from sqlalchemy import delete

from src.models import AstroEvent, GeoPlace
from src.services import geonames, weather
from src.services.astro import store

LOC = {"name": "Sítio", "latitude": -22.9, "longitude": -47.06, "elevation_m": 680, "timezone": "America/Sao_Paulo", "bortle": 4}


async def _location(world, headers=None):
    r = await world.client.post("/locations", json=LOC, headers=headers or world.ha)
    assert r.status_code == 201, r.text
    return r.json()


async def _rig(world, camera_payload, lens_payload):
    cam = (await world.client.post("/equipment", json=camera_payload, headers=world.ha)).json()
    lens = (await world.client.post("/equipment", json=lens_payload, headers=world.ha)).json()
    return (await world.client.post("/rigs", json={"name": "Kit paisagem", "camera_id": cam["id"], "optic_id": lens["id"]}, headers=world.ha)).json()


async def test_local_primeiro_vira_padrao_e_isolamento(world):
    a1 = await _location(world)
    assert a1["is_default"] is True
    a2 = await _location(world)
    assert a2["is_default"] is False
    r = await world.client.put(f"/locations/{a2['id']}", json={**LOC, "is_default": True}, headers=world.ha)
    assert r.json()["is_default"] is True
    lst = (await world.client.get("/locations", headers=world.ha)).json()
    assert [l["is_default"] for l in lst].count(True) == 1
    # outro usuário: 404 em tudo
    assert (await world.client.put(f"/locations/{a1['id']}", json=LOC, headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/locations/{a1['id']}", headers=world.hb)).status_code == 404
    assert (await world.client.get("/locations", headers=world.hb)).json() == []


async def test_fuso_invalido(world):
    r = await world.client.post("/locations", json={**LOC, "timezone": "Marte/Olympus"}, headers=world.ha)
    assert r.status_code == 422


async def test_busca_de_cidades(world):
    await world.db.execute(delete(GeoPlace))
    world.db.add_all([
        GeoPlace(geoname_id=1, name="São Paulo", ascii_name="Sao Paulo", country_code="BR", admin1="São Paulo",
                 latitude=-23.55, longitude=-46.63, elevation_m=760, population=12_000_000, timezone="America/Sao_Paulo"),
        GeoPlace(geoname_id=2, name="São Pedro", ascii_name="Sao Pedro", country_code="BR", admin1="São Paulo",
                 latitude=-22.55, longitude=-47.91, elevation_m=580, population=30_000, timezone="America/Sao_Paulo"),
        GeoPlace(geoname_id=3, name="Manaus", ascii_name="Manaus", country_code="BR", admin1="Amazonas",
                 latitude=-3.1, longitude=-60.02, elevation_m=90, population=2_000_000, timezone="America/Manaus"),
    ])
    await world.db.flush()
    r = await world.client.get("/geo/search", params={"q": "são p"}, headers=world.ha)
    assert [p["name"] for p in r.json()] == ["São Paulo", "São Pedro"]
    r = await world.client.get("/geo/nearest", params={"lat": -3.0, "lon": -60.1}, headers=world.ha)
    assert r.json()["timezone"] == "America/Manaus"


def test_parser_geonames():
    row = "\t".join(["3448439", "São Paulo", "Sao Paulo", "", "-23.5475", "-46.63611", "P", "PPLA", "BR", "", "27", "", "", "",
                     "10021295", "", "769", "America/Sao_Paulo", "2024-01-01"])
    places = list(geonames.parse_cities([row], {"BR.27": "Sao Paulo"}))
    assert places[0]["admin1"] == "Sao Paulo" and places[0]["elevation_m"] == 769 and places[0]["timezone"] == "America/Sao_Paulo"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cities1000.txt", row + "\n")
    assert buf.getvalue()  # o formato do zip é o que `load` espera (cities1000.txt na raiz)


async def test_perfil_da_noite_com_kit(world, camera_payload, lens_payload):
    loc = await _location(world)
    rig = await _rig(world, camera_payload, lens_payload)
    r = await world.client.post("/planner/night", json={"date": "2027-05-08", "location_id": loc["id"], "rig_id": rig["id"],
                                                        "target_key": "milky-way-core"}, headers=world.ha)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["profile"]["target"]["name"] == "Núcleo da Via Láctea"
    assert body["recommendation"]["mode"] == "landscape" and body["recommendation"]["exposure_s"] >= 1
    # kit ou local de outra pessoa: 404
    r = await world.client.post("/planner/night", json={"date": "2027-05-08", "location_id": loc["id"]}, headers=world.hb)
    assert r.status_code == 404
    loc_b = await _location(world, world.hb)
    r = await world.client.post("/planner/night", json={"date": "2027-05-08", "location_id": loc_b["id"], "rig_id": rig["id"]}, headers=world.hb)
    assert r.status_code == 404


async def test_perfil_por_coordenadas_e_alvo_invalido(world):
    base = {"date": "2027-05-08", "latitude": -23.5, "longitude": -46.6, "timezone": "America/Sao_Paulo"}
    assert (await world.client.post("/planner/night", json=base, headers=world.ha)).status_code == 200
    r = await world.client.post("/planner/night", json={**base, "target_key": "nao-existe"}, headers=world.ha)
    assert r.status_code == 422
    r = await world.client.post("/planner/night", json={"date": "2027-05-08"}, headers=world.ha)
    assert r.status_code == 422
    r = await world.client.post("/planner/night", json={**base, "date": "2070-01-01"}, headers=world.ha)
    assert r.status_code == 422


async def test_sessao_ciclo_completo(world, camera_payload, lens_payload):
    loc = await _location(world)
    rig = await _rig(world, camera_payload, lens_payload)
    r = await world.client.post("/sessions", json={"title": "Via Láctea no sítio", "night_date": "2027-05-08",
                                                   "location_id": loc["id"], "rig_id": rig["id"], "target_key": "milky-way-core"}, headers=world.ha)
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["plan"]["recommendation"]["lights"] >= 10
    assert "series" not in s["plan"]["night"]
    assert s["checklist"] and all(not i["done"] for i in s["checklist"])
    items = [{**i, "done": True} if n == 0 else i for n, i in enumerate(s["checklist"])]
    r = await world.client.put(f"/sessions/{s['id']}", json={"checklist": items, "status": "done"}, headers=world.ha)
    assert r.json()["checklist"][0]["done"] is True and r.json()["status"] == "done"
    night = await world.client.get(f"/sessions/{s['id']}/night", headers=world.ha)
    assert night.status_code == 200 and len(night.json()["series"]) == 145
    # outro usuário não vê, não edita, não apaga
    assert (await world.client.get(f"/sessions/{s['id']}", headers=world.hb)).status_code == 404
    assert (await world.client.put(f"/sessions/{s['id']}", json={"title": "x"}, headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/sessions/{s['id']}", headers=world.hb)).status_code == 404
    # local apagado: o retrato continua servindo, mas recalcular pede outro local
    await world.client.delete(f"/locations/{loc['id']}", headers=world.ha)
    assert (await world.client.get(f"/sessions/{s['id']}/night", headers=world.ha)).status_code == 200
    assert (await world.client.post(f"/sessions/{s['id']}/recalculate", headers=world.ha)).status_code == 409
    assert (await world.client.delete(f"/sessions/{s['id']}", headers=world.ha)).status_code == 204


async def test_calendario_gera_na_fila_e_lista(world, monkeypatch):
    from src.api import sky_routes

    queued = []
    monkeypatch.setattr(sky_routes, "_request_year", lambda y: queued.append(y))
    await world.db.execute(delete(AstroEvent).where(AstroEvent.year == 2030))
    years = await store.generated_years(world.db)
    years.pop("2030", None)
    from src.services.ai.router import set_setting

    await set_setting(world.db, store.SETTING, years)
    await world.db.flush()

    r = await world.client.get("/events", params={"year": 2030}, headers=world.ha)
    assert r.json() == {"generating": True, "items": []} and queued == [2030]

    await store.store_year(world.db, 2030)
    await world.db.flush()
    r = await world.client.get("/events", params={"year": 2030, "month": 11, "kinds": ["eclipse_solar"]}, headers=world.ha)
    body = r.json()
    assert body["generating"] is False
    assert [e["code"] for e in body["items"]] == ["eclipse:solar:2030-11-25"]
    ev = body["items"][0]

    loc = await _location(world)
    r = await world.client.get(f"/events/{ev['id']}/local", params={"location_id": loc["id"]}, headers=world.ha)
    assert r.status_code == 200 and "visible" in r.json()["local"]
    r = await world.client.get(f"/events/{ev['id']}/local", params={"location_id": loc["id"]}, headers=world.hb)
    assert r.status_code == 404  # local de outra pessoa

    # regerar mantém os ids (sessões ligadas continuam apontando para o mesmo evento)
    await store.store_year(world.db, 2030)
    await world.db.flush()
    again = (await world.client.get(f"/events/{ev['id']}", headers=world.ha))
    assert again.status_code == 200
    assert (await world.client.get("/events", params={"year": 2030, "kinds": ["nada"]}, headers=world.ha)).status_code == 422


async def test_previsao_do_tempo(world, monkeypatch):
    loc = await _location(world)

    async def fake(lat, lon, alt):
        assert (lat, lon) == (LOC["latitude"], LOC["longitude"])
        series = []
        for h in range(0, 24):
            series.append({"time": f"2027-05-08T{h:02d}:00:00Z", "data": {"instant": {"details": {
                "cloud_area_fraction": 5.0, "air_temperature": 12.0, "dew_point_temperature": 11.0, "wind_speed": 2.0}}}})
        series += [{"time": f"2027-05-09T{h:02d}:00:00Z", "data": {"instant": {"details": {
            "cloud_area_fraction": 80.0, "air_temperature": 10.0, "dew_point_temperature": 4.0, "wind_speed": 9.0}}}} for h in range(0, 15)]
        return {"properties": {"timeseries": series}}

    monkeypatch.setattr(weather, "fetch_forecast", fake)
    r = await world.client.get("/weather", params={"location_id": loc["id"], "date": "2027-05-08"}, headers=world.ha)
    body = r.json()
    assert body["source"] == "MET Norway" and len(body["hours"]) == 24  # meio-dia a meio-dia (15h UTC)
    a = body["assessment"]
    assert a["available"] and a["dew_risk"] and a["max_wind_ms"] == 9.0 and len(a["notes"]) == 2

    async def broken(*_):
        raise weather.WeatherUnavailable("teste")

    monkeypatch.setattr(weather, "fetch_forecast", broken)
    r = await world.client.get("/weather", params={"location_id": loc["id"], "date": "2027-05-08"}, headers=world.ha)
    assert r.status_code == 503


async def test_alvos(world):
    r = await world.client.get("/targets", headers=world.ha)
    keys = {t["key"] for t in r.json()}
    assert {"milky-way-core", "m42", "moon", "planet:jupiter"} <= keys


@pytest.mark.parametrize("path", ["/locations", "/sessions", "/targets"])
async def test_exige_login(world, path):
    assert (await world.client.get(path)).status_code == 401
