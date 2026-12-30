"""Vídeo planetário e mosaico da Lua, com dados sintéticos de resposta conhecida."""
import struct

import cv2
import numpy as np
import pytest

from src.services import treatment_advisor
from src.services.frames import diagnosis as diag
from src.services.frames import preflight
from src.services.imaging import analysis, lunar, mosaic, planetary, quality, video
from src.services.imaging import stack as st
from src.services.imaging import io as imgio
from src.services.imaging.io import UnreadableFrame
from src.services.imaging.stretch import save_jpeg
from src.services.imaging_options import required_preset, resolve_params
from tests.test_lunar import _moon

W, H = 200, 160


def _planet(dx=0.0, dy=0.0, r=30.0):
    yy, xx = np.mgrid[0:H * 2, 0:W * 2] / 2
    x, y = xx - W / 2 - dx, yy - H / 2 - dy
    disk = np.clip((r - np.hypot(x, y)) * 2, 0, 1)
    bands = 0.7 + 0.2 * np.sin(y / r * 14) - 0.3 * np.exp(-((x / r - 0.3) / 0.18) ** 2 - ((y / r - 0.35) / 0.12) ** 2)
    return (bands * disk).astype(np.float32)


def _ser(path, n=80, big=False, color=0, seed=3, empty=False):
    rng = np.random.default_rng(seed)
    with open(path, "wb") as fh:
        fh.write(b"LUCAM-RECORDER" + struct.pack("<7i", 0, color, 0, W, H, 12, n) + b" " * 120 + struct.pack("<2q", 0, 0))
        for _ in range(n):
            p = np.zeros((H, W), np.float32)
            if not empty:
                p = cv2.resize(cv2.GaussianBlur(_planet(*rng.normal(0, 5, 2)), (0, 0), 2 * rng.uniform(0.8, 2.4)), (W, H), interpolation=cv2.INTER_AREA)
            p = np.clip(p * 0.6 + 0.02 + rng.normal(0, 0.03, (H, W)), 0, 1)
            fh.write((p * 4095).astype(">u2" if big else "<u2").tobytes())
    return path


@pytest.mark.parametrize("big", [False, True])
def test_ser_le_as_duas_ordens_de_bytes(tmp_path, big):
    src = video.VideoSource(_ser(tmp_path / "a.ser", n=4, big=big))
    frames = list(src.frames([0, 3, 99]))
    assert [i for i, _ in frames] == [0, 3] and (src.width, src.height, src.n) == (W, H, 4)
    assert 0.2 < float(np.percentile(frames[0][1].data, 97)) < 0.8


def test_ser_bayer_e_cortado(tmp_path):
    p = tmp_path / "c.ser"
    img = np.zeros((H, W), np.uint16)
    img[0::2, 0::2] = 3000   # só o vermelho do RGGB
    p.write_bytes(b"LUCAM-RECORDER" + struct.pack("<7i", 0, 8, 0, W, H, 12, 10) + b" " * 120 + struct.pack("<2q", 0, 0) + img.tobytes() * 3)
    src = video.VideoSource(p)
    assert src.n == 3        # o cabeçalho promete 10, o arquivo só tem 3
    rgb = video.to_rgb_linear(next(src.frames())[1])
    assert rgb[..., 0].mean() > 0.5 and rgb[..., 1:].max() == 0
    (tmp_path / "ruim.ser").write_bytes(b"nada")
    with pytest.raises(UnreadableFrame):
        video.VideoSource(tmp_path / "ruim.ser")


def test_avi_e_lido(tmp_path):
    path = str(tmp_path / "v.avi")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 25, (W, H))
    for k in range(6):
        out.write(np.full((H, W, 3), (0, 0, 40 * k), np.uint8))
    out.release()
    src = video.VideoSource(path)
    got = dict(src.frames([1, 5]))
    assert src.duration_s == pytest.approx(6 / 25) and set(got) == {1, 5}
    assert got[5].data[..., 0].mean() > 0.7 > got[5].data[..., 2].mean()   # RGB, não BGR


def test_video_do_planeta_vence_o_melhor_quadro(tmp_path):
    out = planetary.stack_planetary([("v", _ser(tmp_path / "j.ser", n=160))], lambda *_: None)
    info = out["planetary"]
    q = quality.compare(out["stack_stats"], out["frame_stats"], info["frames_used"], info["frames_used"] + info["frames_bad"])
    assert q["winner"] == "stack" and q["noise_gain"] > 3 and info["frames_used"] == 48 and info["upscale"] == 2 and out["used"] == ["v"]
    truth = _planet()   # já em 2x
    n = out["image"].shape[0]
    y, x = (truth.shape[0] - n) // 2, (truth.shape[1] - n) // 2
    t = cv2.GaussianBlur(truth, (0, 0), 2)[max(y, 0):y + n, max(x, 0):x + n]
    assert np.corrcoef(t.ravel(), out["image"][..., 0].ravel())[0, 1] > 0.98


def test_video_sem_planeta_explica(tmp_path):
    p = _ser(tmp_path / "vazio.ser", n=12, empty=True)
    assert planetary.measure_video(p)[1]["video"]["found_pct"] < 10
    with pytest.raises(st.StackError, match="Não encontrei o planeta"):
        planetary.stack_planetary([("v", p)], lambda *_: None)


def test_tratamento_do_planeta_alinha_canais_e_usa_a_cor_tipica():
    base = cv2.resize(_planet(), (W, H), interpolation=cv2.INTER_AREA) * 0.5
    img = np.stack([np.roll(base, 3, 0) * 0.6, base, np.roll(base, -3, 0) * 0.8], axis=2)
    aligned, shifts = planetary.align_channels(img)
    assert all(abs(s - 3) < 0.4 for s in shifts)
    out, rep = lunar.treat(aligned, resolve_params("planet", {}), region=planetary.region(aligned, "mars"))
    med = np.median(out[planetary._bright(aligned.mean(axis=2))], axis=0)
    assert rep["color_calibration"] == "typical" and med[0] > med[1] > med[2] and out.max() <= 1
    a = analysis.analyze_planet(img)
    adv = treatment_advisor.advise(a, {"quality": {"winner": "stack", "noise_gain": 12, "reasons": ["ok"]}})
    assert adv["preset"] == "planet" and "dispersion" in {p["key"] for p in adv["problems"]}


# ---------------------------------------------------------------- mosaico

def _tiles(tmp_path, boxes, whole):
    out = []
    for k, (x, y) in enumerate(boxes):
        a = np.deg2rad([1.5, -2.0, 0.7, -0.5][k % 4])
        m = np.array([[np.cos(a), -np.sin(a), x], [np.sin(a), np.cos(a), y]])
        t = cv2.warpAffine(whole, m, (560, 460), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP) * [1.0, 0.85, 1.1, 0.95][k % 4]
        p = tmp_path / f"t{k}.jpg"
        save_jpeg(np.clip(t, 0, 1), p, max_side=5000, quality=97)
        out.append((f"t{k}", p))
    return out


def test_mosaico_reconstroi_a_lua_inteira(tmp_path):
    whole = _moon(450, 390, r=330, noise=0.002, h=780, w=900)
    files = _tiles(tmp_path, [(20, 20), (330, 10), (15, 310), (325, 315)], whole)
    save_jpeg(np.random.default_rng(1).random((460, 560, 3)).astype(np.float32), tmp_path / "outra.jpg", max_side=5000)
    out = mosaic.stack_mosaic([*files, ("outra", tmp_path / "outra.jpg")], None, tmp_path / "w", lambda *_: None)
    info = out["mosaic"]
    assert set(out["used"]) == {"t0", "t1", "t2", "t3"} and [d["id"] for d in out["dropped"]] == ["outra"]
    assert info["residual_px"] < 1 and info["area_gain"] > 1.5 and mosaic.compare_mosaic(info)["winner"] == "stack"
    d = lunar.find_disk(out["image"].mean(axis=2))
    assert d is not None and abs(d["r"] - 330) < 4 and d["cut_pct"] < 1
    final, rep = lunar.treat(out["image"], resolve_params("lunar", {}))
    assert np.isfinite(final).all() and quality.check_render(final, final, d)["issues"] == []


def test_mosaico_sem_sobreposicao_explica(tmp_path):
    files = [(f"m{k}", tmp_path / f"m{k}.jpg") for k in range(2)]
    for k, (_, p) in enumerate(files):
        save_jpeg(np.random.default_rng(k).random((300, 300, 3)).astype(np.float32), p, max_side=5000)
    with pytest.raises(st.StackError, match="não se encaixam|2 fotos"):
        mosaic.stack_mosaic(files, None, tmp_path / "w", lambda *_: None)


def test_close_sem_limbo_tambem_e_tratado():
    close = lunar.to_linear(_moon(280, 210, r=900, noise=0.002))
    out, rep = lunar.treat(close, resolve_params("lunar", {}))
    assert rep["radius_px"] is None and 0.2 < float(np.median(out)) < 0.9 and out.max() <= 1


# ---------------------------------------------------------------- conferência

def _f(i, metrics, **over):
    return {"id": f"l{i}", "frame_type": "light", "status": "ready", "user_decision": None, "exif": {"exposure_s": 0.01, "iso": 100}, "metrics": metrics, **over}


def _check(frames, kind=None, mode="auto"):
    d = diag.diagnose(frames, {}, kind)
    ok = [f for f in frames if d["frames"][f["id"]]["decision"] == "accept"]
    return d, preflight.check(frames, ok, kind, mode)


def test_conferencia_de_video():
    v = {"video": {"frames": 3000, "duration_s": 240, "found_pct": 60, "diameter_px": 30, "clipped_pct": 0, "surface": False}, "disk": None}
    d, p = _check([_f(0, v), _f(1, {"stars": 2})], "planet")
    assert d["summary"]["mode"] == p["mode"] == "planetary" and p["use_ids"] == ["l0"] and p["can_start"]
    assert {"rotation", "lost", "small"} <= {w["code"] for w in p["warnings"]}
    forced = preflight.check([_f(0, v)], [_f(0, v)], "planet", "deep_sky")
    assert not forced["can_start"] and "video_ignored" in {w["code"] for w in forced["warnings"]}


def test_conferencia_sugere_mosaico_quando_tudo_esta_cortado():
    cut = {"disk": {"radius_frac": 0.8, "cut_pct": 40.0, "sharpness": 0.01}}
    d, p = _check([_f(i, cut) for i in range(4)] + [_f(9, cut, user_decision="reject")], "moon")
    assert d["summary"]["mode"] == p["mode"] == "mosaic" and len(p["use_ids"]) == 4 and p["can_start"]
    whole = {"disk": {"radius_frac": 0.4, "cut_pct": 0.0, "sharpness": 0.01}}
    assert _check([_f(i, whole) for i in range(3)] + [_f(9, cut)], "moon")[1]["mode"] == "lunar"
    assert _check([_f(i, {"disk": None, "stars": 3}) for i in range(3)], "moon")[1]["mode"] == "mosaic"


def test_preset_exigido_por_metodo():
    assert required_preset({"mode": "mosaic"}) == required_preset({"mode": "planetary", "planetary": {"surface": True}}) == "lunar"
    assert required_preset({"mode": "planetary", "planetary": {"surface": False}}) == "planet"
    assert required_preset({"mode": "deep_sky"}) is None and required_preset({}) is None


def test_raw_corrompido_vira_mensagem_clara(tmp_path, monkeypatch):
    """O LibRaw às vezes abre o arquivo cortado e só falha ao decodificar."""
    rawpy = pytest.importorskip("rawpy")

    class Broken:
        color_desc, raw_pattern, white_level, camera_whitebalance, raw_type = b"RGBG", None, 1, [], None

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def postprocess(self, **_):
            raise rawpy.LibRawError("data corrupted")

    monkeypatch.setattr(rawpy, "imread", lambda _: Broken())
    with pytest.raises(UnreadableFrame, match="incompleto"):
        imgio.read_frame(tmp_path / "x.cr2")


def test_miniatura_de_video_mono(tmp_path):
    frame = planetary.measure_video(_ser(tmp_path / "m.ser", n=6))[0]
    save_jpeg(planetary.to_rgb_linear(frame), tmp_path / "m.jpg", max_side=200)
    assert cv2.imread(str(tmp_path / "m.jpg")) is not None
