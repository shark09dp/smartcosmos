"""API das Fases 3 e 4: upload em streaming, cota de armazenamento, duplicados, isolamento (404), diagnóstico, jobs e
limpeza ao apagar. A fila é trocada por uma lista (`queued`): nada vai para o Redis nos testes."""
import uuid

import numpy as np
import pytest
from sqlalchemy import select

from src.core.config import settings
from src.models import AstroFrame, ProcessingJob, QuotaReservation
from src.services import jobs, storage
from src.services.frames import diagnosis as diag
from tests import synthetic as syn


@pytest.fixture
def queued(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_ROOT", str(tmp_path / "storage"))
    sent: list[tuple[str, tuple]] = []

    async def fake_enqueue(task, *args):
        sent.append((task, tuple(str(a) for a in args)))

    monkeypatch.setattr(jobs, "enqueue", fake_enqueue)

    async def no_progress(_job_id):
        return None

    monkeypatch.setattr(jobs, "read_progress", no_progress)
    return sent


async def _session(world, headers=None, title="M42 no quintal"):
    r = await world.client.post("/sessions", json={"title": title, "night_date": "2026-12-18"}, headers=headers or world.ha)
    assert r.status_code == 201, r.text
    return r.json()


def _fits(seed=0, value=None) -> bytes:
    if value is not None:
        return syn.fits_bytes(np.full((64, 64), value, np.float32))
    return syn.fits_bytes(syn.render(syn.star_positions(30, 64, 64, seed=seed, margin=6), 64, 64, seed=seed))


async def _upload(world, sid, body: bytes, name="light_001.fits", frame_type="light", headers=None):
    return await world.client.post(f"/sessions/{sid}/frames", params={"filename": name, "frame_type": frame_type},
                                   content=body, headers=headers or world.ha)


async def _usage(world, headers):
    items = (await world.client.get("/me/usage", headers=headers)).json()["items"]
    return next(i for i in items if i["kind"] == "storage_bytes")


async def test_upload_conta_cota_e_enfileira_analise(world, queued):
    s = await _session(world)
    body = _fits(1)
    r = await _upload(world, s["id"], body)
    assert r.status_code == 201, r.text
    frame = r.json()
    assert frame["status"] == "uploaded" and frame["size_bytes"] == len(body) and frame["ext"] == "fits"
    assert queued == [("analyze", (frame["id"],))]
    assert storage.abs_path(storage.frame_rel(world.a.id, uuid.UUID(s["id"]), uuid.UUID(frame["id"]), "fits")).read_bytes() == body
    usage = await _usage(world, world.ha)
    assert usage["used"] == len(body) and usage["reserved"] == 0


async def test_resumo_das_sessoes(world, queued):
    s = await _session(world)
    await _upload(world, s["id"], _fits(60))
    await _upload(world, s["id"], _fits(value=0.01), name="d.fits", frame_type="dark")
    rows = (await world.client.get("/processing/sessions", headers=world.ha)).json()
    row = next(r for r in rows if r["id"] == s["id"])
    assert row["counts"] == {"light": 1, "dark": 1, "flat": 0, "bias": 0, "flat_dark": 0} and row["has_plan"] is False
    assert (await world.client.get("/processing/sessions", headers=world.hb)).json() == []


async def test_upload_repetido_nao_duplica(world, queued):
    s = await _session(world)
    body = _fits(2)
    first = (await _upload(world, s["id"], body)).json()
    r = await _upload(world, s["id"], body, name="copia.fits")
    assert r.status_code == 200 and r.json()["duplicate"] is True and r.json()["id"] == first["id"]
    assert (await _usage(world, world.ha))["used"] == len(body)
    assert len(queued) == 1


async def test_upload_recusa_formato_e_tamanho(world, queued, monkeypatch):
    s = await _session(world)
    assert (await _upload(world, s["id"], b"abc", name="nota.txt")).status_code == 415
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 0)
    assert (await _upload(world, s["id"], b"abc", name="a.fits")).status_code == 413
    assert (await _usage(world, world.ha))["used"] == 0


async def test_upload_respeita_cota_do_plano(world, queued):
    s = await _session(world)
    from src.models import Plan

    plan = await world.db.get(Plan, world.a.plan_id)
    plan.max_storage_bytes = 1000
    await world.db.flush()
    r = await _upload(world, s["id"], _fits(3))
    assert r.status_code == 409 and "Armazenamento" in r.json()["detail"]


async def test_frames_isolados_por_usuario(world, queued):
    s = await _session(world)
    frame = (await _upload(world, s["id"], _fits(4))).json()
    hb = world.hb
    assert (await world.client.get(f"/sessions/{s['id']}/frames", headers=hb)).status_code == 404
    assert (await _upload(world, s["id"], _fits(5), headers=hb)).status_code == 404
    assert (await world.client.patch(f"/frames/{frame['id']}", json={"user_decision": "reject"}, headers=hb)).status_code == 404
    assert (await world.client.delete(f"/frames/{frame['id']}", headers=hb)).status_code == 404
    assert (await world.client.post(f"/frames/{frame['id']}/reanalyze", headers=hb)).status_code == 404
    assert (await world.client.get(f"/sessions/{s['id']}/diagnosis", headers=hb)).status_code == 404
    assert (await world.client.post(f"/sessions/{s['id']}/stack", json={}, headers=hb)).status_code == 404
    assert (await world.client.post(f"/sessions/{s['id']}/copilot", json={}, headers=hb)).status_code == 404
    bulk = {"ids": [frame["id"]], "action": "delete"}
    sb = await _session(world, hb, "da B")
    assert (await world.client.post(f"/sessions/{sb['id']}/frames/bulk", json=bulk, headers=hb)).status_code == 404


async def test_link_assinado_so_abre_o_arquivo_do_dono(world, queued):
    s = await _session(world)
    frame = (await _upload(world, s["id"], _fits(6))).json()
    rel = storage.frame_rel(world.a.id, uuid.UUID(s["id"]), uuid.UUID(frame["id"]), "fits")
    good = storage.sign(world.a.id, rel, "x.fits")
    r = await world.client.get(f"/files/{good}")
    assert r.status_code == 200 and len(r.content) == frame["size_bytes"]
    forged = storage.sign(world.b.id, rel)  # B assinando um caminho de A: recusado
    assert (await world.client.get(f"/files/{forged}")).status_code == 404
    assert (await world.client.get("/files/token-invalido")).status_code == 404


async def test_excluir_frame_devolve_espaco(world, queued):
    s = await _session(world)
    frame = (await _upload(world, s["id"], _fits(7))).json()
    assert (await world.client.delete(f"/frames/{frame['id']}", headers=world.ha)).status_code == 204
    assert (await _usage(world, world.ha))["used"] == 0
    assert (await world.client.get(f"/sessions/{s['id']}/frames", headers=world.ha)).json() == []


async def _ready(world, frame_id, frame_type="light", metrics=None, exif=None):
    f = await world.db.get(AstroFrame, uuid.UUID(frame_id))
    f.status, f.frame_type = "ready", frame_type
    f.metrics = metrics or {"stars": 80, "hfr_px": 2.0, "eccentricity": 0.2, "background": 0.05, "saturated_pct": 0}
    f.exif = exif or {"exposure_s": 30.0, "iso": 800}
    await world.db.flush()


async def test_diagnostico_e_decisao_manual(world, queued):
    s = await _session(world)
    ids = [(await _upload(world, s["id"], _fits(10 + i), name=f"l{i}.fits")).json()["id"] for i in range(4)]
    for fid in ids[:3]:
        await _ready(world, fid)
    await _ready(world, ids[3], metrics={"stars": 80, "hfr_px": 5.0, "eccentricity": 0.2, "background": 0.05, "saturated_pct": 0})
    frames = {f["id"]: f for f in (await world.client.get(f"/sessions/{s['id']}/frames", headers=world.ha)).json()}
    assert frames[ids[3]]["suggested"] == "reject" and frames[ids[3]]["flags"][0]["code"] == "blur"
    assert frames[ids[0]]["decision"] == "accept" and frames[ids[0]]["thumb_url"] is None
    d = (await world.client.get(f"/sessions/{s['id']}/diagnosis", headers=world.ha)).json()
    codes = {f["code"] for f in d["findings"]}
    assert {"no_darks", "no_flats", "rejected"} <= codes
    assert d["summary"]["lights_accepted"] == 3 and d["summary"]["integration_s"] == 90
    # A pessoa manda mais que a sugestão.
    r = await world.client.patch(f"/frames/{ids[3]}", json={"user_decision": "accept"}, headers=world.ha)
    assert r.status_code == 200
    d = (await world.client.get(f"/sessions/{s['id']}/diagnosis", headers=world.ha)).json()
    assert d["summary"]["lights_accepted"] == 4


async def test_empilhamento_reserva_cota_e_escolhe_os_melhores(world, queued):
    s = await _session(world)
    ids = [(await _upload(world, s["id"], _fits(20 + i), name=f"l{i}.fits")).json()["id"] for i in range(3)]
    dark = (await _upload(world, s["id"], _fits(value=0.01), name="d.fits", frame_type="dark")).json()["id"]
    await _ready(world, ids[0], metrics={"stars": 80, "hfr_px": 2.4, "eccentricity": 0.2, "background": 0.05, "saturated_pct": 0})
    await _ready(world, ids[1], metrics={"stars": 80, "hfr_px": 2.0, "eccentricity": 0.2, "background": 0.05, "saturated_pct": 0})
    await _ready(world, ids[2])
    await _ready(world, dark, frame_type="dark", metrics={"median": 0.01})
    r = await world.client.post(f"/sessions/{s['id']}/stack", json={"sigma_low": 2.5}, headers=world.ha)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["kind"] == "stack" and job["status"] == "queued"
    assert job["params"]["light_ids"][-1] == ids[0]       # o de pior HFR por último; o melhor é a referência
    assert job["params"]["dark_ids"] == [dark] and job["params"]["sigma_low"] == 2.5
    assert queued[-1] == ("stack", (job["id"],))
    res = (await world.db.execute(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id))).scalars().all()
    assert {r.kind for r in res} == {"full_stacks", "storage_bytes"}
    # Um por vez por sessão.
    assert (await world.client.post(f"/sessions/{s['id']}/stack", json={}, headers=world.ha)).status_code == 409
    # Cancelar um job na fila libera as reservas.
    r = await world.client.post(f"/jobs/{job['id']}/cancel", headers=world.ha)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert (await world.db.execute(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id))).scalars().all() == []


async def test_empilhamento_de_varias_noites_e_flat_darks(world, queued):
    s1 = await _session(world, title="Noite 1")
    s2 = await _session(world, title="Noite 2")
    a = [(await _upload(world, s1["id"], _fits(50 + i), name=f"a{i}.fits")).json()["id"] for i in range(2)]
    b = [(await _upload(world, s2["id"], _fits(60 + i), name=f"b{i}.fits")).json()["id"] for i in range(2)]
    fd = (await _upload(world, s2["id"], _fits(value=0.02), name="fd.fits", frame_type="flat_dark")).json()["id"]
    for fid in a + b:
        await _ready(world, fid)
    await _ready(world, fd, frame_type="flat_dark", metrics={"median": 0.02})
    body = {"extra_session_ids": [s2["id"]], "drizzle": 2, "pixfrac": 0.6, "debayer": "bilinear", "cosmetic": False}
    r = await world.client.post(f"/sessions/{s1['id']}/stack", json=body, headers=world.ha)
    assert r.status_code == 201, r.text
    p = r.json()["params"]
    assert set(p["light_ids"]) == set(a + b)
    assert p["groups"][0]["session_id"] == s2["id"] and set(p["groups"][0]["light_ids"]) == set(b)
    assert p["groups"][0]["flat_dark_ids"] == [fd]
    assert (p["drizzle"], p["pixfrac"], p["debayer"], p["cosmetic"]) == (2, 0.6, "bilinear", False)
    # Sessão de outra pessoa: 404; a própria sessão como "extra": 422.
    other = await _session(world, headers=world.hb)
    assert (await world.client.post(f"/sessions/{s2['id']}/stack", json={"extra_session_ids": [other["id"]]}, headers=world.ha)).status_code == 404
    assert (await world.client.post(f"/sessions/{s2['id']}/stack", json={"extra_session_ids": [s2["id"]]}, headers=world.ha)).status_code == 422


async def test_empilhar_exige_analise_concluida(world, queued):
    s = await _session(world)
    for i in range(2):
        await _upload(world, s["id"], _fits(30 + i), name=f"l{i}.fits")
    r = await world.client.post(f"/sessions/{s['id']}/stack", json={}, headers=world.ha)
    assert r.status_code == 409 and "análise" in r.json()["detail"]


async def _done_stack(world, sid) -> ProcessingJob:
    rel = storage.job_rel(world.a.id, uuid.UUID(sid), uuid.uuid4())
    job = ProcessingJob(user_id=world.a.id, session_id=uuid.UUID(sid), kind="stack", status="done", storage_bytes=1000,
                        result={"files": {"fits": f"{rel}/stack.fits"}, "width": 100, "height": 80, "used": ["a", "b"], "integration_s": 60})
    world.db.add(job)
    await world.db.flush()
    return job


async def test_tratamento_preview_e_final(world, queued):
    s = await _session(world)
    stack_job = await _done_stack(world, s["id"])
    r = await world.client.post(f"/jobs/{stack_job.id}/process", json={"preset": "nebula", "overrides": {"saturation": 1.8}}, headers=world.ha)
    assert r.status_code == 201, r.text
    prev = r.json()
    assert prev["kind"] == "process_preview" and prev["params"]["params"]["saturation"] == 1.8
    assert prev["params"]["params"]["stretch"] == 0.7  # o resto vem do preset
    assert queued[-1] == ("process_preview", (prev["id"],))
    r = await world.client.post(f"/jobs/{stack_job.id}/process", json={"preset": "natural", "preview": False, "formats": ["jpg", "fits"]}, headers=world.ha)
    final = r.json()
    assert final["kind"] == "process" and final["params"]["formats"] == ["jpg", "fits"]
    assert final["params"]["max_export_px"] == 2048  # plano free
    bad = await world.client.post(f"/jobs/{stack_job.id}/process", json={"preset": "x"}, headers=world.ha)
    assert bad.status_code == 422
    assert (await world.client.post(f"/jobs/{stack_job.id}/process", json={}, headers=world.hb)).status_code == 404


async def test_copiloto_so_com_fatos_e_sem_dados_pessoais(world, queued):
    s = await _session(world, title="Sítio do Fulano")
    fid = (await _upload(world, s["id"], _fits(40), name="IMG_9999.fits")).json()["id"]
    await _ready(world, fid)
    stack_job = await _done_stack(world, s["id"])
    r = await world.client.post(f"/sessions/{s['id']}/copilot", json={"stack_job_id": str(stack_job.id)}, headers=world.ha)
    assert r.status_code == 201, r.text
    job = r.json()
    prompt = job["params"]["prompt"]
    assert "IMG_9999" not in prompt and "Sítio do Fulano" not in prompt and "latitude" not in prompt
    assert "no_flats" not in prompt and "Sem flats" in prompt  # vai o texto do achado, não o código
    assert queued[-1] == ("copilot", (job["id"],))


ANALYSIS = {
    "width": 3000, "height": 2000, "channels": 3, "background_snr": 40,
    "gradient": {"amplitude_pct": 18, "brightest_side": "base", "radial_share": 0.2, "vignetting_pct": 0},
    "signal": {"extended_area_pct": 30, "dynamic_range": 3, "object_snr": 6},
    "stars": {"count_per_mp": 300, "fwhm_px": 3.0, "fwhm_arcsec": 6.0, "elongation": 0.05, "saturated_pct": 0.0},
    "color": {"bg_r_over_g": 1.3, "bg_b_over_g": 0.9, "green_excess_pct": 5}, "black_clip_pct": 0, "hot_pixels_per_mp": 1,
    "fov_deg": [3, 2], "capabilities": {"gradient_ai": False, "denoise_ai": False, "bm3d": False},
    "astrometry": {"summary": {"ra_deg": 83.8, "dec_deg": -5.4, "scale_arcsec": 2.0}, "file": "u/x/astrometry.json"},
}


async def test_recomendacao_de_tratamento_e_reanalise(world, queued):
    s = await _session(world)
    stack_job = await _done_stack(world, s["id"])
    stack_job.result = {**stack_job.result, "analysis": ANALYSIS, "masters": {"dark": True}}
    await world.db.flush()
    r = await world.client.get(f"/jobs/{stack_job.id}/advice", headers=world.ha)
    assert r.status_code == 200, r.text
    body = r.json()
    keys = {p["key"] for p in body["advice"]["problems"]}
    assert {"gradient", "color_cast", "green", "noise"} <= keys
    assert body["advice"]["params"]["color_calibration"] == "photometric"
    assert (await world.client.get(f"/jobs/{stack_job.id}/advice", headers=world.hb)).status_code == 404
    # O tratamento usa a astrometria da análise.
    r = await world.client.post(f"/jobs/{stack_job.id}/process", json={"preset": "nebula"}, headers=world.ha)
    assert r.json()["params"]["astrometry_file"] == "u/x/astrometry.json"
    # Reanálise com alvo digitado: vira um job na fila light com as dicas.
    r = await world.client.post(f"/jobs/{stack_job.id}/analyze", json={"target_key": "m42", "scale_arcsec": 2.5}, headers=world.ha)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["kind"] == "analysis" and job["params"]["hints"]["scale_arcsec"] == 2.5
    assert job["params"]["hints"]["ra_deg"] == pytest.approx(83.82, abs=0.2)
    assert queued[-1] == ("analysis", (job["id"],))
    again = await world.client.post(f"/jobs/{stack_job.id}/analyze", json={}, headers=world.ha)
    assert again.status_code == 409  # já há uma em andamento
    assert (await world.client.post(f"/jobs/{stack_job.id}/analyze", json={"target_key": "nada"}, headers=world.ha)).status_code in (404, 409, 422)


async def test_explicacao_da_ia_so_com_fatos(world, queued):
    s = await _session(world, title="Sítio do Fulano")
    stack_job = await _done_stack(world, s["id"])
    r = await world.client.post(f"/jobs/{stack_job.id}/advice/ai", headers=world.ha)
    assert r.status_code == 409  # sem análise
    stack_job.result = {**stack_job.result, "analysis": ANALYSIS}
    await world.db.flush()
    r = await world.client.post(f"/jobs/{stack_job.id}/advice/ai", headers=world.ha)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["kind"] == "treatment_ai" and job["params"]["ai_task"] == "treatment_advice"
    prompt = job["params"]["prompt"]
    assert "Sítio do Fulano" not in prompt and "astrometry.json" not in prompt
    assert "Modelar o fundo" in prompt  # conhecimento do problema de gradiente
    assert queued[-1] == ("treatment_ai", (job["id"],))
    advice = (await world.client.get(f"/jobs/{stack_job.id}/advice", headers=world.ha)).json()
    assert advice["ai"]["id"] == job["id"]


def test_dicas_de_plate_solving_por_prioridade():
    from types import SimpleNamespace

    from src.api.processing_routes import _hints
    from src.schemas.processing import AnalyzeIn

    session = SimpleNamespace(target_key="m31", plan={"rig": {"name": "T3i + SV48P", "pixel_um": 4.3, "focal_mm": 500}})
    h = _hints(session, None, None)
    assert h["center_source"].startswith("alvo") and h["target_kind"] == "galaxy"
    assert h["scale_arcsec"] == pytest.approx(1.774, abs=0.01)
    ref = SimpleNamespace(exif={"ra_str": "05 35 17", "dec_str": "-05 23 28", "focal_mm": 250.0, "pixel_um": 2.9})
    h = _hints(session, ref, None)
    assert h["center_source"] == "cabeçalho do arquivo" and h["ra_deg"] == pytest.approx(83.82, abs=0.01)
    assert h["dec_deg"] == pytest.approx(-5.391, abs=0.01) and h["scale_arcsec"] == pytest.approx(2.393, abs=0.01)
    h = _hints(session, ref, AnalyzeIn(ra_deg=10.0, dec_deg=41.0, scale_arcsec=3.0))
    assert (h["ra_deg"], h["scale_arcsec"], h["center_source"]) == (10.0, 3.0, "digitado")


async def test_apagar_sessao_apaga_arquivos_e_devolve_cota(world, queued):
    s = await _session(world)
    await _upload(world, s["id"], _fits(50))
    await _done_stack(world, s["id"])
    folder = storage.abs_path(storage.session_rel(world.a.id, uuid.UUID(s["id"])))
    assert folder.exists()
    assert (await world.client.delete(f"/sessions/{s['id']}", headers=world.ha)).status_code == 204
    assert not folder.exists()
    assert (await _usage(world, world.ha))["used"] == 0


def test_diagnostico_puro_rastro_e_nuvem():
    base = {"stars": 100, "hfr_px": 2.0, "eccentricity": 0.2, "background": 0.05, "saturated_pct": 0}
    frames = [{"id": f"f{i}", "frame_type": "light", "status": "ready", "exif": {"exposure_s": 20}, "metrics": dict(base), "user_decision": None} for i in range(5)]
    frames[1]["metrics"]["eccentricity"] = 0.8
    frames[2]["metrics"]["stars"] = 30
    frames.append({"id": "flat", "frame_type": "flat", "status": "ready", "exif": {}, "metrics": {"median": 0.95}, "user_decision": None})
    d = diag.diagnose(frames)
    assert d["frames"]["f1"]["flags"][0]["code"] == "trail" and d["frames"]["f1"]["decision"] == "reject"
    assert d["frames"]["f2"]["flags"][0]["code"] == "cloud"
    assert d["summary"]["lights_accepted"] == 3
    assert "flat_level" in {f["code"] for f in d["findings"]}
    assert d["ready_to_stack"] is True


# ------------------------------------------------------------------ envio retomável e retenção

async def test_envio_em_partes_retoma_do_ponto_certo(world, queued):
    s = await _session(world)
    body = _fits(70)
    r = await world.client.post(f"/sessions/{s['id']}/uploads", json={"filename": "grande.fits", "size": len(body), "frame_type": "light"}, headers=world.ha)
    assert r.status_code == 201, r.text
    up = r.json()
    assert up["offset"] == 0 and up["part_bytes"] > 0
    half = len(body) // 2
    r = await world.client.put(f"/uploads/{up['id']}", params={"offset": 0}, content=body[:half], headers=world.ha)
    assert r.json() == {"done": False, "offset": half}
    # "Caiu a conexão": o navegador pergunta onde parou e manda o resto.
    assert (await world.client.get(f"/uploads/{up['id']}", headers=world.ha)).json()["offset"] == half
    assert (await world.client.put(f"/uploads/{up['id']}", params={"offset": 0}, content=body[:10], headers=world.ha)).status_code == 409
    assert (await world.client.get(f"/uploads/{up['id']}", headers=world.hb)).status_code == 404
    r = await world.client.put(f"/uploads/{up['id']}", params={"offset": half}, content=body[half:], headers=world.ha)
    assert r.status_code == 200, r.text
    done = r.json()
    assert done["done"] and done["frame"]["filename"] == "grande.fits" and not done["frame"]["duplicate"]
    assert queued[-1] == ("analyze", (done["frame"]["id"],))
    assert (await _usage(world, world.ha))["used"] == len(body)
    assert (await world.client.get(f"/uploads/{up['id']}", headers=world.ha)).status_code == 404
    # Mesmo conteúdo de novo, em partes: não duplica e devolve a cota reservada.
    up2 = (await world.client.post(f"/sessions/{s['id']}/uploads", json={"filename": "copia.fits", "size": len(body)}, headers=world.ha)).json()
    r = await world.client.put(f"/uploads/{up2['id']}", params={"offset": 0}, content=body, headers=world.ha)
    assert r.json()["frame"]["duplicate"] is True
    assert (await world.db.execute(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id))).scalars().all() == []


async def test_envio_em_partes_cancelado_libera_a_cota(world, queued):
    s = await _session(world)
    up = (await world.client.post(f"/sessions/{s['id']}/uploads", json={"filename": "x.cr2", "size": 5000}, headers=world.ha)).json()
    assert (await world.client.delete(f"/uploads/{up['id']}", headers=world.hb)).status_code == 404
    assert (await world.client.delete(f"/uploads/{up['id']}", headers=world.ha)).status_code == 204
    assert (await world.db.execute(select(QuotaReservation).where(QuotaReservation.user_id == world.a.id))).scalars().all() == []
    bad = await world.client.post(f"/sessions/{s['id']}/uploads", json={"filename": "x.exe", "size": 10}, headers=world.ha)
    assert bad.status_code == 415


async def test_retencao_apaga_original_so_com_empilhamento_e_avisa(world, queued):
    from datetime import datetime, timedelta, timezone

    from src.services.retention import archive_expired

    s = await _session(world)
    fid = (await _upload(world, s["id"], _fits(80), name="velho.fits")).json()["id"]
    await _ready(world, fid)
    frame = await world.db.get(AstroFrame, uuid.UUID(fid))
    frames = (await world.client.get(f"/sessions/{s['id']}/frames", headers=world.ha)).json()
    assert frames[0]["expires_at"] is not None and frames[0]["original_url"].startswith("/files/")  # plano free: 7 dias
    later = datetime.now(timezone.utc) + timedelta(days=8)
    assert await archive_expired(world.db, later) == 0  # sem empilhamento pronto, nada sai
    await _done_stack(world, s["id"])
    used_before = (await _usage(world, world.ha))["used"]
    assert await archive_expired(world.db, later) == 1
    await world.db.refresh(frame)
    assert frame.status == "archived" and frame.size_bytes == 0
    assert not storage.abs_path(frame.path).exists()
    assert (await _usage(world, world.ha))["used"] < used_before
    out = (await world.client.get(f"/sessions/{s['id']}/frames", headers=world.ha)).json()[0]
    assert out["original_url"] is None and out["expires_at"] is None


MOON_DISK = {"radius_frac": 0.4, "radius_px": 1400, "cut_pct": 0.0, "sharpness": 0.015, "clipped_pct": 0.0, "lit_pct": 99.0}


async def test_lua_conferencia_previa_e_job(world, queued):
    s = await _session(world, title="Lua")
    ids = [(await _upload(world, s["id"], _fits(100 + i), name=f"m{i}.fits")).json()["id"] for i in range(4)]
    flat = (await _upload(world, s["id"], _fits(value=0.9), name="f.fits", frame_type="flat")).json()["id"]
    for i, fid in enumerate(ids):
        await _ready(world, fid, metrics={"stars": 4, "disk": MOON_DISK}, exif={"exposure_s": 0.0125 if i else 0.04, "iso": 100})
    await _ready(world, flat, frame_type="flat", metrics={"median": 1.0})
    url = f"/sessions/{s['id']}/stack/preflight"
    p = (await world.client.get(url, headers=world.ha)).json()
    assert p["mode"] == "lunar" and set(p["use_ids"]) == set(ids[1:]) and p["can_start"] and p["needs_confirmation"]
    assert (await world.client.get(url, headers=world.hb)).status_code == 404
    r = await world.client.post(f"/sessions/{s['id']}/stack", json={}, headers=world.ha)
    assert r.status_code == 201, r.text
    params = r.json()["params"]
    assert params["mode"] == "lunar" and set(params["light_ids"]) == set(ids[1:]) and params["flat_ids"] == [] and params["left_out"] == 1


async def test_preset_da_lua_so_em_resultado_da_lua(world, queued):
    s = await _session(world)
    job = await _done_stack(world, s["id"])
    job.result = {**job.result, "mode": "lunar", "quality": {"winner": "frame", "reasons": ["x"]}}
    await world.db.flush()
    url = f"/jobs/{job.id}/process"
    assert (await world.client.post(url, json={"preset": "nebula"}, headers=world.ha)).status_code == 422
    r = await world.client.post(url, json={"preset": "lunar", "source": "stack"}, headers=world.ha)
    assert r.status_code == 201 and r.json()["params"]["source"] == "stack"


async def test_medir_de_novo_em_lote(world, queued):
    s = await _session(world)
    fid = (await _upload(world, s["id"], _fits(120))).json()["id"]
    await _ready(world, fid)
    r = await world.client.post(f"/sessions/{s['id']}/frames/bulk", json={"ids": [fid], "action": "reanalyze"}, headers=world.ha)
    assert r.status_code == 200 and queued[-1] == ("analyze", (fid,))
