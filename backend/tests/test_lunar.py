"""Lua: detecção do disco, empilhamento pela superfície, tratamento e garantia de qualidade (dados sintéticos)."""
import numpy as np
import pytest
from scipy.ndimage import gaussian_filter, shift

from src.services import treatment_advisor
from src.services.frames import diagnosis as diag
from src.services.frames import preflight
from src.services.imaging import analysis, lunar, quality
from src.services.imaging import stack as st
from src.services.imaging.stretch import save_jpeg
from src.services.imaging_options import resolve_params
from tests import synthetic as syn

H, W, R = 420, 560, 130


def _moon(cx=280.0, cy=210.0, r=R, noise=0.01, seed=0, phase=None, level=0.5, h=H, w=W):
    """Lua em RGB (curva de tela): textura fixa que acompanha o disco, limbo nítido e ruído por foto."""
    rng = np.random.default_rng(99)
    tex = gaussian_filter(rng.normal(0, 1, (h, w)), 3)
    fine = gaussian_filter(rng.normal(0, 1, (h, w)), 1.5)
    tex = 1 + 0.18 * tex / tex.std() + 0.1 * fine / fine.std()
    tex = shift(tex, (cy - h / 2, cx - w / 2), order=3, mode="wrap")
    yy, xx = np.mgrid[0:h, 0:w]
    disk = np.clip(r - np.hypot(xx - cx, yy - cy) + 0.5, 0, 1)
    if phase is not None:  # terminador: meia elipse
        disk = disk * np.clip((xx - cx) + phase * np.sqrt(np.clip(r * r - (yy - cy) ** 2, 0, None)), 0, 1)
    img = np.clip(level * tex, 0.05, 1) * disk
    rgb = np.stack([img * 1.05, img, img * 0.85], axis=2) + 0.01
    return np.clip(rgb + np.random.default_rng(seed).normal(0, noise, rgb.shape), 0, 1).astype(np.float32)


def _files(tmp_path, n=8, noise=0.02, **kw):
    rng = np.random.default_rng(5)
    out = []
    for i in range(n):
        dx, dy = rng.uniform(-18, 18, 2)
        p = tmp_path / f"m{i}.jpg"
        save_jpeg(_moon(280 + dx, 210 + dy, noise=noise, seed=i + 1, **kw), p, max_side=10_000, quality=98)
        out.append((f"m{i}", p))
    return out


@pytest.mark.parametrize("cx,cy,phase", [(280, 210, None), (250.4, 190.7, None), (280, 210, 0.3), (280, 210, -0.4)])
def test_acha_o_disco_inteiro_e_em_fase(cx, cy, phase):
    d = lunar.find_disk(_moon(cx, cy, phase=phase).mean(axis=2))
    assert d is not None and d["cut_pct"] == 0
    assert abs(d["cx"] - cx) < 4 and abs(d["cy"] - cy) < 4 and abs(d["r"] - R) < 4


def test_mede_a_lua_cortada():
    d = lunar.find_disk(_moon(280, 60).mean(axis=2))
    assert d is not None and abs(d["r"] - R) < 5 and 15 < d["cut_pct"] < 40


def test_ceu_profundo_nao_e_lua():
    stars = syn.render(syn.star_positions(150, H, W), H, W)
    assert lunar.find_disk(stars) is None
    yy, xx = np.mgrid[0:H, 0:W]
    galaxy = 0.02 + 0.6 * np.exp(-np.hypot(xx - 280, yy - 210) / 45)
    assert lunar.find_disk(galaxy.astype(np.float32)) is None
    assert lunar.find_disk(np.full((H, W), 0.8, np.float32)) is None


def test_empilhamento_da_lua_vence_a_foto_sozinha(tmp_path):
    files = _files(tmp_path)
    save_jpeg(_moon(280, 40), tmp_path / "cortada.jpg", max_side=10_000, quality=98)
    save_jpeg(np.zeros((H, W, 3), np.float32), tmp_path / "preta.jpg", max_side=10_000, quality=98)
    out = lunar.stack_lunar([*files, ("cortada", tmp_path / "cortada.jpg"), ("preta", tmp_path / "preta.jpg")], None, tmp_path / "w", lambda *_: None, keep_pct=100)
    assert set(out["used"]) == {f for f, _ in files}
    assert {d["id"] for d in out["dropped"]} == {"cortada", "preta"}
    q = quality.compare(out["stack_stats"], out["frame_stats"], len(out["used"]), 10)
    assert q["winner"] == "stack" and q["noise_gain"] > 2 and q["detail_ratio"] > 0.85
    assert np.isfinite(out["image"]).all() and out["image"].shape == out["best_frame"].shape


def test_dark_em_jpg_nao_aparece_como_aplicado(tmp_path, monkeypatch):
    monkeypatch.setattr(lunar, "build_masters", lambda *a: {"dark": np.zeros((H, W), np.float32)})
    out = lunar.stack_lunar(_files(tmp_path, n=3), object(), tmp_path / "w", lambda *_: None, keep_pct=100)
    assert out["masters"] == {}


def test_keep_pct_usa_so_as_mais_nitidas(tmp_path):
    out = lunar.stack_lunar(_files(tmp_path, n=10), None, tmp_path / "w", lambda *_: None, keep_pct=50)
    assert len(out["used"]) == 5 and len(out["not_sharp"]) == 5


def test_sem_lua_explica(tmp_path):
    p = tmp_path / "x.jpg"
    save_jpeg(np.zeros((H, W, 3), np.float32), p, max_side=10_000)
    with pytest.raises(st.StackError, match="Lua inteira"):
        lunar.stack_lunar([("a", p), ("b", p)], None, tmp_path / "w", lambda *_: None)
    with pytest.raises(st.StackError, match="Não encontrei a Lua"):
        lunar.best_single([("a", p)])


def test_tratamento_neutro_nitido_e_sem_defeito():
    img = lunar.to_linear(_moon(noise=0.003))
    out, rep = lunar.treat(img, resolve_params("lunar", {}), noise=0.002)
    d = lunar.find_disk(out.mean(axis=2))
    m = lunar.lit_mask(out.mean(axis=2), d["cx"], d["cy"], d["r"])
    med = np.median(out[m], axis=0)
    assert rep["color_calibration"] == "lunar" and np.ptp(med) < 0.03   # cor puxada corrigida
    assert out.min() >= 0 and out.max() <= 1 and np.median(out[:40, :40]) < 0.03
    assert lunar.sharpness(out.mean(axis=2), m) > lunar.sharpness(lunar.to_srgb(img).mean(axis=2), m)
    assert quality.check_render(out, lunar.to_srgb(img), d)["issues"] == []


def test_comparacao_escolhe_a_foto_quando_o_empilhamento_piora():
    frame = {"noise": 0.01, "detail": [0.02, 0.03]}
    assert quality.compare({"noise": 0.003, "detail": [0.019, 0.03]}, frame, 20, 22)["winner"] == "stack"
    assert quality.compare({"noise": 0.003, "detail": [0.005, 0.01]}, frame, 20, 22)["winner"] == "frame"   # borrou
    assert quality.compare({"noise": 0.0099, "detail": [0.02, 0.03]}, frame, 20, 22)["winner"] == "frame"   # não ganhou
    deep = quality.compare_deep(0.0, 3, 58)     # o caso real que motivou isto
    assert deep["winner"] == "frame" and "3 de 58" in " ".join(deep["reasons"])
    assert quality.compare_deep(4.0, 40, 42)["winner"] == "stack"


def test_conferencia_acha_estouro_e_borda_colorida():
    before = _moon(noise=0)
    d = lunar.find_disk(before.mean(axis=2))
    assert any("estourada" in i for i in quality.check_render(np.clip(before * 3, 0, 1), before, d)["issues"])
    blue = before.copy()
    yy, xx = np.mgrid[0:H, 0:W]
    blue[np.abs(np.hypot(xx - 280, yy - 210) - R) < 3] = (0, 0, 1)
    assert "cor falsa na borda da Lua" in quality.check_render(blue, before, d)["issues"]


# ---------------------------------------------------------------- conferência antes de processar (puro Python)

def _light(i, exp=0.0125, disk=True, **over):
    d = {"radius_frac": 0.4, "cut_pct": 0.0, "sharpness": 0.015, "clipped_pct": 0.0, "lit_pct": 99, **over} if disk else None
    return {"id": f"l{i}", "frame_type": "light", "status": "ready", "user_decision": None,
            "exif": {"exposure_s": exp, "iso": 100, "width": 5184, "height": 3456, "color": "rgb", "linear": False},
            "metrics": {"stars": 5, "hfr_px": 5.0, "eccentricity": 0.8, "background": 0.02, "disk": d}}


def test_conferencia_sugere_lua_separa_exposicoes_e_ignora_flat_branco():
    frames = [_light(i) for i in range(12)] + [_light(20 + i, exp=0.04) for i in range(3)] + [_light(30, cut_pct=20)]
    frames.append({"id": "f", "frame_type": "flat", "status": "ready", "exif": {}, "metrics": {"median": 1.0}})
    d = diag.diagnose(frames, {}, None)
    assert d["summary"]["mode"] == "lunar" and d["frames"]["l0"]["decision"] == "accept" and d["frames"]["l30"]["decision"] == "reject"
    ok = [f for f in frames if f["frame_type"] == "light" and d["frames"][f["id"]]["decision"] == "accept"]
    p = preflight.check(frames, ok, None)
    assert p["mode"] == "lunar" and len(p["use_ids"]) == 12 and len(p["left_ids"]) == 3 and p["ignored_flat_ids"] == ["f"]
    assert {"mixed_exposure", "cut", "bad_flats", "jpg"} <= {w["code"] for w in p["warnings"]}
    assert p["can_start"] and p["needs_confirmation"]
    wrong = preflight.check(frames, ok, None, "deep_sky")
    assert wrong["warnings"][0]["severity"] == "danger" and wrong["suggested"] == "lunar"


def test_conferencia_planeta_e_ceu_profundo():
    far = [_light(i, disk=False) for i in range(5)]
    d = diag.diagnose(far, {}, "planet")
    assert d["summary"]["mode"] == "planetary" and d["summary"]["lights_accepted"] == 5
    assert preflight.check(far, far, "planet")["mode"] == "planetary" and preflight.check(far[:1], far[:1], "planet")["mode"] == "single"
    assert preflight.check(far, far, "nebula")["mode"] == "deep_sky"
    old = [{**f, "metrics": {"stars": 1800}} for f in far]   # medidas de antes do método lunar
    assert "reanalyze" in {w["code"] for w in preflight.check(old, old, "moon")["warnings"]}


def test_recomendacao_da_lua_segue_a_comparacao():
    a = analysis.analyze_lunar(lunar.to_linear(_moon()), 1.77)
    assert a["kind"] == "lunar" and abs(a["moon"]["radius_px"] - R) < 4
    good = treatment_advisor.advise(a, {"quality": {"winner": "stack", "noise_gain": 5.0, "reasons": ["ok"]}, "frames": 28})
    bad = treatment_advisor.advise(a, {"quality": {"winner": "frame", "noise_gain": None, "reasons": ["só 3 de 58 fotos alinharam"]}})
    assert good["preset"] == bad["preset"] == "lunar"
    assert good["params"]["deconvolution"] > bad["params"]["deconvolution"] and bad["params"]["denoise"] == "wavelet"
