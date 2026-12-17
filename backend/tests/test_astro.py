"""Cálculos astronômicos conferidos com valores publicados (NASA/Espenak para eclipses, IMO para chuvas, almanaques)."""
from datetime import date, datetime, timezone

import pytest

from src.services import planner
from src.services.astro import events as gen
from src.services.astro import local
from src.services.astro.night import night_profile, phase_name

SP = (-23.55, -46.63, 760, "America/Sao_Paulo")


@pytest.fixture(scope="module")
def ev2027():
    return {e["code"]: e for e in gen.generate_year(2027)}


def test_eclipses_solares_batem_com_a_nasa():
    # Catálogo NASA (Espenak): 2027-02-06 anular γ=-0,2952 às 16:00 UT; 2027-08-02 total γ=0,1421 às 10:07 UT;
    # 2029: quatro parciais.
    e27 = {e["code"]: e for e in gen.solar_eclipse_events(2027)}
    ann, tot = e27["eclipse:solar:2027-02-06"], e27["eclipse:solar:2027-08-02"]
    assert ann["data"]["eclipse_type"] == "annular" and ann["data"]["gamma"] == pytest.approx(0.295, abs=0.005)
    assert tot["data"]["eclipse_type"] == "total" and tot["data"]["gamma"] == pytest.approx(0.142, abs=0.005)
    assert abs((tot["peak_at"] - datetime(2027, 8, 2, 10, 7, tzinfo=timezone.utc)).total_seconds()) < 180
    assert [e["data"]["eclipse_type"] for e in gen.solar_eclipse_events(2029)] == ["partial"] * 4


def test_eclipses_lunares_e_oposicoes(ev2027):
    lunar = [c for c in ev2027 if c.startswith("eclipse:lunar:")]
    assert lunar == ["eclipse:lunar:2027-02-20", "eclipse:lunar:2027-07-18", "eclipse:lunar:2027-08-17"]
    assert ev2027["opposition:mars:2027"]["peak_at"].date() == date(2027, 2, 19)
    assert ev2027["opposition:jupiter:2027"]["peak_at"].date() == date(2027, 2, 11)
    assert ev2027["opposition:saturn:2027"]["peak_at"].date() == date(2027, 10, 18)


def test_fases_e_chuvas(ev2027):
    phases = [e for e in ev2027.values() if e["kind"] == "moon_phase"]
    assert 48 <= len(phases) <= 50
    assert ev2027["shower:PER:2027"]["peak_at"].strftime("%m-%d") in ("08-12", "08-13")
    assert ev2027["shower:GEM:2027"]["peak_at"].strftime("%m-%d") in ("12-14", "12-15")
    qua = ev2027["shower:QUA:2027"]
    assert qua["starts_at"].year == 2026 and qua["peak_at"].month == 1
    assert ev2027["shower:PER:2027"]["source"] == "imo"


def test_codigos_estaveis(ev2027):
    again = {e["code"] for e in gen.generate_year(2027)}
    assert again == set(ev2027)


def test_noite_em_sao_paulo():
    p = night_profile(date(2027, 1, 7), *SP, "m42")
    assert p["sun"]["sunset"].startswith("2027-01-07T18:5")
    assert "2027-01-07T20:1" <= p["sun"]["astronomical_dusk"] <= "2027-01-07T20:40"
    assert p["moon"]["illumination"] < 0.02 and p["moon"]["phase_name"] == "Lua Nova"
    assert p["rating"] == "excelente"
    assert p["target"]["max_alt_dark"] == pytest.approx(72, abs=2)
    assert len(p["series"]) == 145
    assert any("Nebulosa de Órion" in s for s in p["summary"])


def test_lua_cheia_atrapalha():
    p = night_profile(date(2027, 6, 19), *SP)
    assert p["moon"]["illumination"] > 0.95
    assert p["moonless_dark_hours"] < 1
    assert p["rating"] in ("ruim", "regular")


def test_nome_da_fase():
    assert phase_name(0) == "Lua Nova" and phase_name(180) == "Lua Cheia" and phase_name(95) == "Quarto Crescente"


def test_eclipse_local(ev2027):
    luxor = local.solar_eclipse_local(ev2027["eclipse:solar:2027-08-02"]["peak_at"], 25.69, 32.64, 90, "Africa/Cairo")
    assert luxor["visible"] and luxor["local_type"] == "total"
    assert not local.solar_eclipse_local(ev2027["eclipse:solar:2027-08-02"]["peak_at"], *SP)["visible"]
    sp = local.solar_eclipse_local(ev2027["eclipse:solar:2027-02-06"]["peak_at"], *SP)
    assert sp["visible"] and sp["local_type"] == "partial" and 0.5 < sp["obscuration"] < 0.95


def test_recomendacao_tripe_fixo():
    p = night_profile(date(2027, 5, 8), *SP)
    rig = {"sensor_w_mm": 23.5, "sensor_h_mm": 15.6, "pixel_um": 3.9, "focal_mm": 14, "f_number": 2.8, "tracking": False, "best_iso": None}
    rec = planner.recommend(p, rig, max_lights=20)
    assert rec["mode"] == "landscape"
    assert rec["exposure_s"] == int(rec["exposure_math"]["recommended_s"])
    assert rec["iso"] == "1600"
    assert set(rec["calibration"]) == {"darks", "flats", "bias"}
    items = planner.checklist(rec["mode"], tracking=False)
    assert any("Estabilização" in i["text"] for i in items) and not any("alinhamento polar" in i["text"] for i in items)


def test_recomendacao_lua_sem_kit():
    p = night_profile(date(2027, 6, 19), *SP, "moon")
    rec = planner.recommend(p, None, None)
    assert rec["mode"] == "moon" and rec["calibration"] == {}


def test_ranking_de_alvos_igual_ao_perfil():
    from src.services.astro.catalog import TARGETS
    from src.services.astro.night import rank_targets

    ranked = rank_targets(date(2027, 1, 7), *SP, TARGETS)
    assert len(ranked) == len(TARGETS)
    assert ranked == sorted(ranked, key=lambda x: (-x["hours_moonless"], -x["hours_dark"], -(x["max_alt_dark"] or -90)))
    m42 = next(r for r in ranked if r["key"] == "m42")
    full = night_profile(date(2027, 1, 7), *SP, "m42")["target"]
    assert (m42["hours_moonless"], m42["max_alt_dark"]) == (full["hours_moonless"], full["max_alt_dark"])
