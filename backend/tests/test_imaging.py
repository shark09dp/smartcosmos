"""Processamento de imagem das Fases 3 e 4 com dados sintéticos: EXIF, leitura, métricas, debayer, empilhamento e
tratamento. Roda sem banco (só numpy, astropy, sep, astroalign, OpenCV e scikit-image)."""
import numpy as np
import pytest

from src.core import license_mode
from src.core.config import settings
from src.services.imaging import exif, graxpert, metrics, process
from src.services.imaging import io as imgio
from src.services.imaging import stack as st
from tests import synthetic as syn

H, W = 360, 480


def test_exif_de_raw_tipo_tiff(tmp_path):
    p = tmp_path / "IMG_0001.CR2"
    p.write_bytes(syn.tiff_with_exif(iso=1600, exposure=(30, 1)))
    out = exif.read_exif(p)
    assert out["iso"] == 1600
    assert out["exposure_s"] == 30.0
    assert out["camera"] == "Canon EOS 600D"
    assert out["date_taken"] == "2026-12-18T22:15:03"


def test_exif_arquivo_estranho_nao_quebra(tmp_path):
    p = tmp_path / "x.cr2"
    p.write_bytes(b"lixo" * 100)
    assert exif.read_exif(p) == {}


def test_fits_bayer_e_cabecalho(tmp_path):
    rgb = np.dstack([np.full((8, 8), v, np.float32) for v in (0.8, 0.5, 0.2)])
    p = tmp_path / "l.fits"
    p.write_bytes(syn.fits_bytes(syn.mosaic(rgb, "RGGB"), {"BAYERPAT": "RGGB", "EXPTIME": 10.0, "IMAGETYP": "Light Frame", "GAIN": 120}))
    f = imgio.read_frame(p)
    assert f.kind == "cfa" and f.pattern == "RGGB"
    meta = imgio.read_metadata(p, f)
    assert meta["exposure_s"] == 10.0 and meta["gain"] == 120 and meta["color"] == "cfa"


def test_deslocamento_do_bayer_pelo_cabecalho():
    assert imgio._shift_pattern("RGGB", 1, 0) == "GRBG"
    assert imgio._shift_pattern("RGGB", 0, 1) == "GBRG"
    assert imgio._shift_pattern("RGGB", 1, 1) == "BGGR"


@pytest.mark.parametrize("pattern", ["RGGB", "BGGR", "GRBG", "GBRG"])
def test_debayer_recupera_cor_uniforme(pattern):
    rgb = np.dstack([np.full((16, 16), v, np.float32) for v in (0.8, 0.5, 0.2)])
    out = st.debayer(syn.mosaic(rgb, pattern), pattern)
    assert np.allclose(out[2:-2, 2:-2], rgb[2:-2, 2:-2], atol=1e-5)


def test_metricas_de_estrelas_redondas_e_alongadas():
    stars = syn.star_positions(80, H, W)
    sharp = metrics.measure_light(imgio.Frame(syn.render(stars, H, W, sigma=1.5), "mono"))
    soft = metrics.measure_light(imgio.Frame(syn.render(stars, H, W, sigma=3.0, seed=2), "mono"))
    trail = metrics.measure_light(imgio.Frame(syn.render(stars, H, W, sigma=1.5, elong=3.0, seed=3), "mono"))
    assert 60 <= sharp["stars"] <= 100
    assert soft["hfr_px"] > sharp["hfr_px"] * 1.5
    assert sharp["eccentricity"] < 0.4 < trail["eccentricity"]
    assert abs(trail["elongation_deg"]) < 15  # alongadas na horizontal
    assert sharp["background"] == pytest.approx(0.05, abs=0.01)


def test_metricas_de_calibracao():
    m = metrics.measure_calibration(imgio.Frame(np.full((40, 40), 0.4, np.float32), "mono"))
    assert m["median"] == pytest.approx(0.4)


def _write_lights(tmp_path, n=6, satellite_in=2):
    stars = syn.star_positions(70, H, W, seed=7)
    paths = []
    rng = np.random.default_rng(11)
    for i in range(n):
        dx, dy, ang = (0, 0, 0) if i == 0 else (rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-1.5, 1.5))
        img = syn.render(stars, H, W, seed=100 + i, dx=dx, dy=dy, angle_deg=ang, noise=0.01)
        if i == satellite_in:
            img[150:152, :] = 0.9  # rastro de satélite atravessando o frame
        p = tmp_path / f"light_{i}.fits"
        p.write_bytes(syn.fits_bytes(img))
        paths.append((f"id{i}", p))
    return paths, stars


def test_empilhamento_alinha_rejeita_satelite_e_reduz_ruido(tmp_path):
    lights, _ = _write_lights(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    calls = []
    out = st.stack(st.StackInputs(lights=lights), work, lambda s, f: calls.append(f))
    img = out["image"]
    assert len(out["used"]) == 6 and not out["dropped"]
    assert 1.8 < out["noise_gain"] < 3.0     # 6 frames: ruído cai ~2,4x no ideal
    assert calls and max(calls) <= 1.0
    assert out["rejected_pct"] > 0.3
    # As estrelas continuam no lugar da referência (frame 0): medidas antes e depois batem.
    ref = metrics.measure_light(imgio.Frame(imgio.read_frame(lights[0][1]).data, "mono"))
    res = metrics.measure_light(imgio.Frame(img[..., 0], "mono"))
    assert res["hfr_px"] < ref["hfr_px"] * 1.3  # alinhamento bom: não borrou


def test_rejeicao_tira_o_satelite(tmp_path):
    """Frame 2 tem um rastro de satélite. Sem rejeição ele entra na média (~0,14 acima do fundo); com rejeição, some."""
    lights, _ = _write_lights(tmp_path)
    work = tmp_path / "w"
    work.mkdir()
    with_rej = st.stack(st.StackInputs(lights=lights), work, lambda s, f: None)["image"]
    without = st.stack(st.StackInputs(lights=lights, rejection=False), work, lambda s, f: None)
    assert without["rejected_pct"] == 0.0
    h = min(with_rej.shape[0], without["image"].shape[0])
    w = min(with_rej.shape[1], without["image"].shape[1])
    diff = without["image"][:h, :w, 0] - with_rej[:h, :w, 0]
    assert int((diff > 0.08).sum()) > 400   # o rastro inteiro (~2 px × 480 px) só existe sem rejeição


def test_ruido_por_pixel_ignora_gradiente():
    rng = np.random.default_rng(0)
    flat = rng.normal(0.1, 0.01, (200, 300)).astype(np.float32)[..., None]
    ramp = flat + np.linspace(0, 0.5, 300, dtype=np.float32)[None, :, None]
    assert st.pixel_noise(flat) == pytest.approx(0.01, rel=0.1)
    assert st.pixel_noise(ramp) == pytest.approx(0.01, rel=0.1)


def test_empilhamento_com_frame_sem_estrelas_descarta_e_segue(tmp_path):
    lights, _ = _write_lights(tmp_path, n=4, satellite_in=-1)
    blank = tmp_path / "nuvem.fits"
    blank.write_bytes(syn.fits_bytes(np.full((H, W), 0.2, np.float32)))
    out = st.stack(st.StackInputs(lights=[*lights, ("nuvem", blank)]), tmp_path, lambda s, f: None)
    assert [d["id"] for d in out["dropped"]] == ["nuvem"]
    assert len(out["used"]) == 4


def test_masters_de_dark_e_flat(tmp_path):
    hot = np.zeros((H, W), np.float32)
    hot[50, 60] = 0.5  # pixel quente
    vignette = (0.6 + 0.4 * np.exp(-(((np.mgrid[0:H, 0:W][1] - W / 2) / W) ** 2 + ((np.mgrid[0:H, 0:W][0] - H / 2) / H) ** 2) * 3)).astype(np.float32)
    darks = []
    for i in range(3):
        p = tmp_path / f"dark{i}.fits"
        p.write_bytes(syn.fits_bytes(hot + 0.01))
        darks.append(p)
    flats = []
    for i in range(3):
        p = tmp_path / f"flat{i}.fits"
        p.write_bytes(syn.fits_bytes(vignette * 0.5))
        flats.append(p)
    masters = st.build_masters(st.StackInputs(lights=[], darks=darks, flats=flats), tmp_path)
    light = imgio.Frame((np.full((H, W), 0.1, np.float32) * vignette + hot + 0.01), "mono")
    cal = st.calibrate(light, masters)
    assert cal.data[50, 60] < 0.2                  # pixel quente removido
    corners = [cal.data[5, 5], cal.data[H // 2, W // 2]]
    assert abs(corners[0] / corners[1] - 1) < 0.05  # vinheta corrigida


def test_master_com_tamanhos_diferentes_explica(tmp_path):
    a, b = tmp_path / "a.fits", tmp_path / "b.fits"
    a.write_bytes(syn.fits_bytes(np.zeros((10, 10), np.float32)))
    b.write_bytes(syn.fits_bytes(np.zeros((12, 10), np.float32)))
    with pytest.raises(st.StackError, match="tamanhos diferentes"):
        st.build_masters(st.StackInputs(lights=[], darks=[a, b]), tmp_path)


def test_tratamento_remove_gradiente_e_entrega_imagem_valida():
    stars = syn.star_positions(120, H, W, seed=5)
    mono = syn.render(stars, H, W, gradient=0.15, noise=0.003)
    rgb = np.dstack([mono * 1.1, mono, mono * 0.8]).astype(np.float32)
    out, report = process.run(rgb, process.resolve_params("natural", {"crop_pct": 0}))
    assert out.shape == rgb.shape and out.dtype == np.float32
    assert 0.0 <= float(out.min()) and float(out.max()) <= 1.0
    assert report["gradient"] == "auto" and report["denoise"] == "wavelet"
    left, right = np.median(out[:, :40]), np.median(out[:, -40:])
    assert abs(left - right) < 0.05  # o gradiente da esquerda para a direita sumiu
    assert report["color_factors"] is not None
    assert report["color_factors"][0] < 1 < report["color_factors"][2]  # tirou o excesso de vermelho, repôs o azul


def test_tratamento_mono_e_exportacoes(tmp_path):
    img = syn.render(syn.star_positions(60, H, W), H, W)[..., None]
    out, _ = process.run(img, process.resolve_params("galaxy", {"denoise": "none"}))
    assert out.shape[2] == 1
    for fmt in ("jpg", "png", "tiff", "fits"):
        p = tmp_path / f"final.{fmt}"
        process.export(out, fmt, p)
        assert p.stat().st_size > 0


def test_graxpert_sem_modelo_cai_no_automatico(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MODELS_DIR", str(tmp_path))
    assert graxpert.model_path("bge") is None
    rgb = np.dstack([syn.render(syn.star_positions(60, H, W), H, W, gradient=0.1)] * 3)
    _, used = process.remove_gradient(rgb, "ai", 1.0)
    assert used == "auto"


def test_graxpert_escolhe_a_versao_mais_alta(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MODELS_DIR", str(tmp_path))
    for v in ("1.0.0", "1.10.0", "1.2.0"):
        d = tmp_path / "graxpert" / "bge" / v
        d.mkdir(parents=True)
        (d / "model.onnx").write_bytes(b"x")
    assert graxpert.model_path("bge").parent.name == "1.10.0"
    monkeypatch.setattr(settings, "LICENSE_MODE", "commercial")
    assert graxpert.available("bge") is False
    with pytest.raises(license_mode.NonCommercialBlocked):
        graxpert._session("bge")


def test_bm3d_bloqueado_no_modo_comercial(monkeypatch):
    monkeypatch.setattr(settings, "LICENSE_MODE", "commercial")
    img = np.random.default_rng(0).uniform(0, 1, (32, 32, 3)).astype(np.float32)
    _, used = process.denoise(img, "bm3d", 0.5)
    assert used == "wavelet"
