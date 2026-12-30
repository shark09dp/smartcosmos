"""Avaliação visual pela IA e modo criativo: a IA não aplica nada sozinha e nunca toca no astro."""
import io
import json

import numpy as np
import pytest
from PIL import Image
from sqlalchemy import delete, select

from src.models import AIProvider, AITaskRouting, AIUsageLog
from src.models.processing import ProcessingJob
from src.services import creative, photo_review
from src.services.ai import router as ai_router
from src.services.ai.base import AIProviderError, ImageResult
from tests.test_admin_ai import FakeProvider, _crypto, _set_key  # noqa: F401  (fixture autouse)
from tests.test_processing import _done_stack, _session, queued  # noqa: F401

REPLY = {"summary": "Boa foto.", "score": 8, "better": "tratada", "strengths": ["fundo limpo"],
         "issues": [{"title": "Halo", "where": "borda direita", "severity": "leve", "detail": "contorno claro"}],
         "adjustments": [{"param": "deconvolution", "value": 0.0, "reason": "menos halo"}, {"param": "rm_rf", "value": 1, "reason": "x"},
                         {"param": "scnr", "value": 1, "reason": "não vale na Lua"}, {"param": "saturation", "value": 99, "reason": "cor"}],
         "next_capture": "Use RAW."}


def _moon_jpg(path, size=(600, 500)):
    yy, xx = np.mgrid[0:size[1], 0:size[0]]
    disk = np.hypot(xx - 300, yy - 250) < 180
    img = np.where(disk, 170, 4).astype(np.uint8)
    img[np.hypot(xx - 260, yy - 230) < 50] = 18      # mar escuro dentro do disco
    Image.fromarray(np.dstack([img] * 3)).save(path, quality=97)
    return path


def test_resposta_da_ia_e_limitada_ao_que_existe():
    r = photo_review.parse("```json\n" + json.dumps(REPLY) + "\n```", "lunar", {"deconvolution": 0.75, "saturation": 1.3})
    assert r["params"] == {"deconvolution": 0.45, "saturation": 1.8}     # passo máximo, sem parâmetro inventado
    assert [a["param"] for a in r["adjustments"]] == ["deconvolution", "saturation"] and r["score"] == 8
    d = photo_review.parse(json.dumps({**REPLY, "adjustments": [{"param": "denoise_strength", "value": 0.5, "reason": "r"}]}), "lunar", {"denoise": "none"})
    assert d["params"]["denoise"] == "wavelet"
    for bad in ("não sei", "[]", "{}", '{"summary": ""}'):
        with pytest.raises(ValueError):
            photo_review.parse(bad, "lunar", {})


def test_imagens_vao_reduzidas_e_sem_exif(tmp_path):
    exif = Image.Exif()
    exif[0x010F] = "CameraSecreta"
    Image.new("RGB", (4000, 3000), (50, 60, 70)).save(tmp_path / "a.jpg", exif=exif)
    pics = photo_review.images(tmp_path / "a.jpg", tmp_path / "a.jpg")
    assert len(pics) == 3 and all(b"CameraSecreta" not in p for p in pics)
    assert max(Image.open(io.BytesIO(pics[0])).size) == photo_review.SIDE and Image.open(io.BytesIO(pics[2])).size == (768, 768)


def test_recorte_guarda_os_mares_escuros(tmp_path):
    piece, mask = creative.cutout(Image.open(_moon_jpg(tmp_path / "m.jpg")))
    a = np.asarray(mask)
    assert mask is not None and abs(piece.width - 360) < 14
    assert a[a.shape[0] // 2 - 20, a.shape[1] // 2 - 40] > 250 and a[2, 2] < 10


@pytest.mark.parametrize("fmt", list(creative.FORMATS))
def test_card_em_todos_os_formatos(tmp_path, fmt):
    size = creative.FORMATS[fmt]["size"]
    out = creative.compose_card(_moon_jpg(tmp_path / "m.jpg"), fmt, creative.gradient((300, 400), "sunset"), "Lua sobre a Estação do Coração", "23/12/2026 · 18 fotos", True, True)
    assert out.size == size
    creative.save_result(out, tmp_path / "o.jpg", tmp_path / "t.jpg")
    assert "SmartCosmos" in Image.open(tmp_path / "o.jpg").getexif()[0x0131]


def test_limpeza_so_muda_o_que_foi_marcado(tmp_path):
    rng = np.random.default_rng(0)
    base = rng.integers(40, 90, (400, 600, 3)).astype(np.uint8)
    base[300:, 280:300] = 250      # "poste"
    Image.fromarray(base).save(tmp_path / "p.png")
    regions = [{"x": 0.44, "y": 0.72, "w": 0.08, "h": 0.28}]
    edited = base.copy()
    edited[300:, 280:300] = 65
    edited[20, 20] = 255           # uma "estrela" que a IA inventou fora da área
    buf = io.BytesIO()
    Image.fromarray(edited).save(buf, "PNG")
    out, rep = creative.apply_cleanup(tmp_path / "p.png", buf.getvalue(), regions)
    o = np.asarray(out)
    outside = np.asarray(creative.region_mask((600, 400), regions)) == 0
    assert np.array_equal(o[outside], base[outside]) and o[350, 290].max() < 100 and rep["change_outside"] < 2
    for wrong in (np.roll(255 - base, 90, 1), base[:, :300]):    # refez a cena; cortou o quadro
        b = io.BytesIO()
        Image.fromarray(wrong).save(b, "PNG")
        with pytest.raises(creative.EditRejected):
            creative.apply_cleanup(tmp_path / "p.png", b.getvalue(), regions)


# ---------------------------------------------------------------- rotas e roteador

@pytest.fixture(autouse=True)
async def _limpo(world):
    await world.db.execute(delete(AITaskRouting))
    await world.db.execute(delete(AIProvider))
    await ai_router.set_setting(world.db, "ai_tier_gemini", None)
    await world.db.flush()


async def _treated(world, preset="lunar"):
    s = await _session(world)
    stack = await _done_stack(world, s["id"])
    job = ProcessingJob(user_id=world.a.id, session_id=stack.session_id, kind="process_preview", status="done", source_job_id=stack.id,
                        params={"preset": preset, "params": {"deconvolution": 0.75, "denoise": "none"}}, result={"files": {"after": "x.jpg"}})
    world.db.add(job)
    await world.db.flush()
    return job


async def _route(world, task, model="modelo-a", plan="free"):
    row = {"task": task, "plan_code": plan, "provider": "gemini", "model": model, "max_output_tokens": 500, "temperature": 0.3}
    r = await world.client.put("/admin/ai/routing", json=[row], headers=world.hadmin)
    assert r.status_code == 200, r.text


async def test_avaliacao_cria_job_e_isola(world, queued):  # noqa: F811
    job = await _treated(world)
    assert (await world.client.post(f"/jobs/{job.id}/review", headers=world.hb)).status_code == 404
    r = await world.client.post(f"/jobs/{job.id}/review", headers=world.ha)
    assert r.status_code == 201, r.text
    assert queued[-1] == ("photo_review", (r.json()["id"],)) and "gradient_strength" not in r.json()["params"]["prompt"]
    assert (await world.client.post(f"/jobs/{job.id}/review", headers=world.ha)).status_code == 409


async def test_criativo_sem_ia_funciona_com_chave_gratuita(world, queued):  # noqa: F811
    job = await _treated(world)
    await ai_router.set_setting(world.db, "ai_tier_gemini", "free")
    await _set_key(world, enabled=True)
    await ai_router.set_setting(world.db, "ai_tier_gemini", "free")
    o = (await world.client.get("/creative/options", headers=world.ha)).json()
    assert o["ai_images"] is False and "gratuita" in o["ai_images_reason"]
    url = f"/jobs/{job.id}/creative"
    assert (await world.client.post(url, json={"kind": "card"}, headers=world.hb)).status_code == 404
    r = await world.client.post(url, json={"kind": "card", "title": "Lua"}, headers=world.ha)
    assert r.status_code == 201 and r.json()["params"]["surface"] is True and queued[-1][0] == "creative"
    r = await world.client.post(url, json={"kind": "card", "background": "ai"}, headers=world.ha)
    assert r.status_code == 409 and "gratuita" in r.json()["detail"]
    big = {"kind": "cleanup", "targets": ["wires"], "regions": [{"x": 0, "y": 0, "w": 1, "h": 1}]}
    assert (await world.client.post(url, json=big, headers=world.ha)).status_code == 422
    assert (await world.client.post(url, json={"kind": "cleanup"}, headers=world.ha)).status_code == 422


async def test_imagem_paga_registra_custo_e_respeita_o_teto(world, monkeypatch):
    class Painter(FakeProvider):
        async def generate_image(self, *, model, prompt, images, aspect_ratio, image_size):
            return ImageResult(data=b"img", model=model, tokens_in=1000)

    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: Painter(name, key))
    await _set_key(world, enabled=True, monthly_budget_usd=0.05)
    await _route(world, "creative_image", "gemini-nano-banana-3")
    assert await ai_router.image_blocker(world.db, world.a) is None
    month = await ai_router.month_cost(world.db, "gemini")
    res = await ai_router.generate_image_for_task(world.db, world.a, "creative_image", prompt="p", images=[], image_size="2K")
    assert res.data == b"img" and await ai_router.month_cost(world.db, "gemini") - month == pytest.approx(0.0504)
    log = await world.db.scalar(select(AIUsageLog).where(AIUsageLog.user_id == world.a.id))
    assert log.task == "creative_image" and log.status == "ok"
    with pytest.raises(ai_router.AIUnavailable, match="teto"):
        await ai_router.generate_image_for_task(world.db, world.a, "creative_image", prompt="p", images=[])


async def test_visao_chega_ao_provedor(world, monkeypatch):
    seen = {}

    class Eyes(FakeProvider):
        async def generate(self, *, images=None, schema=None, **kw):
            seen.update(images=images, schema=schema)
            return await super().generate(**kw)

    monkeypatch.setattr(ai_router, "build_provider", lambda name, key: Eyes(name, key))
    await _set_key(world, enabled=True)
    await _route(world, "photo_review")
    await ai_router.generate_for_task(world.db, world.a, "photo_review", system="s", prompt="p", images=[b"x"], schema=photo_review.SCHEMA)
    assert seen == {"images": [b"x"], "schema": photo_review.SCHEMA}


async def test_claude_nao_gera_imagem():
    from src.services.ai.anthropic_provider import AnthropicProvider

    with pytest.raises(AIProviderError):
        await AnthropicProvider("k" * 20).generate_image(model="m", prompt="p", images=[], aspect_ratio=None, image_size="1K")
