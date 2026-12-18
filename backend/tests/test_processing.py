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
    assert row["counts"] == {"light": 1, "dark": 1, "flat": 0, "bias": 0} and row["has_plan"] is False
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
