"""Empilhamento: debayer que preserva bordas, correção cosmética, flat-darks, drizzle 2x e várias noites."""
import numpy as np
import pytest

from src.services.imaging import io as imgio
from src.services.imaging import stack as st
from tests import synthetic as syn

H, W = 160, 240


@pytest.mark.parametrize("pattern", ["RGGB", "BGGR", "GRBG", "GBRG"])
def test_debayer_mhc_recupera_cor_uniforme(pattern):
    rgb = np.dstack([np.full((16, 16), v, np.float32) for v in (0.8, 0.5, 0.2)])
    out = st.debayer(syn.mosaic(rgb, pattern), pattern, "mhc")
    assert np.allclose(out[3:-3, 3:-3], rgb[3:-3, 3:-3], atol=2e-4)


def test_debayer_mhc_tem_menos_cor_falsa_que_o_bilinear():
    """Borda dura cinza (preto/branco): o ideal é zero cor; o "mhc" erra menos que o bilinear."""
    yy, xx = np.mgrid[0:32, 0:32]
    gray = np.where(yy > 0.6 * xx + 5, 0.8, 0.05).astype(np.float32)
    rgb = np.dstack([gray] * 3)
    cfa = syn.mosaic(rgb, "RGGB")

    def chroma(img):
        return float(np.abs(img[..., 0] - img[..., 1]).mean() + np.abs(img[..., 2] - img[..., 1]).mean())

    assert chroma(st.debayer(cfa, "RGGB", "mhc")) < chroma(st.debayer(cfa, "RGGB", "bilinear"))


def test_cosmetica_tira_pixel_quente_e_preserva_estrelas():
    stars = syn.star_positions(40, H, W, seed=2)
    mono = syn.render(stars, H, W, sigma=1.3, noise=0.003)
    rng = np.random.default_rng(5)
    ys, xs = rng.integers(10, H - 10, 25), rng.integers(10, W - 10, 25)
    dirty = mono.copy()
    dirty[ys, xs] = 0.95
    fixed, n = st.cosmetic(imgio.Frame(dirty, "mono"))
    assert n >= 22
    assert np.all(fixed.data[ys, xs] < 0.3)
    # Estrelas: o fluxo total quase não muda.
    assert abs(float(fixed.data.sum()) - float(mono.sum())) / float(mono.sum()) < 0.02


def test_cosmetica_no_bayer_usa_vizinho_da_mesma_cor():
    rgb = np.dstack([np.full((40, 40), v, np.float32) for v in (0.3, 0.5, 0.1)])
    cfa = syn.mosaic(rgb, "RGGB")
    cfa += np.random.default_rng(0).normal(0, 0.002, cfa.shape).astype(np.float32)
    cfa[20, 20] = 0.99  # posição R (linha e coluna pares)
    fixed, n = st.cosmetic(imgio.Frame(cfa, "cfa", "RGGB"))
    assert n >= 1
    assert fixed.data[20, 20] == pytest.approx(0.3, abs=0.02)


def test_flat_dark_substitui_o_bias_no_flat(tmp_path):
    vignette = (0.6 + 0.4 * np.exp(-(((np.mgrid[0:H, 0:W][1] - W / 2) / W) ** 2) * 3)).astype(np.float32)
    flats, fdarks = [], []
    for i in range(3):
        p = tmp_path / f"flat{i}.fits"
        p.write_bytes(syn.fits_bytes(vignette * 0.5 + 0.05))  # 0,05 = nível de preto + corrente de escuro do flat
        flats.append(p)
        q = tmp_path / f"fd{i}.fits"
        q.write_bytes(syn.fits_bytes(np.full((H, W), 0.05, np.float32)))
        fdarks.append(q)
    masters = st.build_masters(st.CalibrationSet(flats=flats, flat_darks=fdarks), tmp_path / "m")
    assert "flat_dark" in masters
    ratio = masters["flat"][H // 2, 5] / masters["flat"][H // 2, W // 2]
    assert ratio == pytest.approx(vignette[H // 2, 5] / vignette[H // 2, W // 2], rel=0.02)


def _lights(tmp_path, n, seed=7, prefix="l", noise=0.01, pattern=None):
    stars = syn.star_positions(60, H, W, seed=seed)
    rng = np.random.default_rng(seed + 1)
    out = []
    for i in range(n):
        dx, dy = (0.0, 0.0) if i == 0 else (rng.uniform(-6, 6), rng.uniform(-6, 6))
        img = syn.render(stars, H, W, seed=100 + i + seed, dx=dx, dy=dy, noise=noise, sigma=1.1)
        p = tmp_path / f"{prefix}{i}.fits"
        if pattern:
            rgb = np.dstack([img * 0.9, img, img * 0.8])
            p.write_bytes(syn.fits_bytes(syn.mosaic(rgb, pattern), {"BAYERPAT": pattern}))
        else:
            p.write_bytes(syn.fits_bytes(img))
        out.append((f"{prefix}{i}", p))
    return out


def test_drizzle_2x_dobra_a_resolucao(tmp_path):
    lights = _lights(tmp_path, 8)
    work = tmp_path / "w"
    work.mkdir()
    out = st.stack(st.StackInputs(lights=lights, drizzle=2, pixfrac=0.7), work, lambda s, f: None)
    img = out["image"]
    assert img.shape[0] > 1.8 * (H - 20) and img.shape[1] > 1.8 * (W - 20)
    assert out["drizzle"]["scale"] == 2 and out["drizzle"]["holes_pct"] < 5
    assert np.isfinite(img).all() and img.min() >= 0
    assert not (work / "calibrated.npy").exists() and not (work / "rejected.npy").exists()


def test_drizzle_no_bayer(tmp_path):
    lights = _lights(tmp_path, 6, pattern="RGGB")
    work = tmp_path / "w"
    work.mkdir()
    out = st.stack(st.StackInputs(lights=lights, drizzle=2, pixfrac=0.8), work, lambda s, f: None)
    img = out["image"]
    assert img.shape[2] == 3 and img.shape[0] > 1.8 * (H - 20)
    med = np.median(img.reshape(-1, 3), axis=0)
    assert med[0] / med[1] == pytest.approx(0.9, rel=0.1)  # cor preservada canal a canal


def test_varias_noites_cada_uma_com_seus_darks(tmp_path):
    a = _lights(tmp_path, 3, seed=7, prefix="a")
    b = _lights(tmp_path, 3, seed=7, prefix="b")  # mesmo campo, outra noite
    # Noite B tem um "brilho de amplificador" em rampa que só o dark dela tira (o ajuste de fundo só tira constante).
    ramp = (0.1 * np.mgrid[0:H, 0:W][1] / W).astype(np.float32)
    for _, p in b:
        p.write_bytes(syn.fits_bytes(imgio.read_frame(p).data + ramp))
    dark_b = []
    for i in range(3):
        q = tmp_path / f"darkb{i}.fits"
        q.write_bytes(syn.fits_bytes(ramp))
        dark_b.append(q)
    work = tmp_path / "w"
    work.mkdir()

    def run(extra):
        inp = st.StackInputs(lights=a + b, extra_sets=[st.CalibrationSet(darks=extra)], light_group={i: 1 for i, _ in b}, rejection=False)
        return st.stack(inp, work, lambda s, f: None)

    out = run(dark_b)
    assert out["nights"] == 2 and len(out["used"]) == 6 and out["masters"] == {"dark": True}

    def tilt(img):
        lum = img[..., 0]
        return float(np.median(lum[:, -30:]) - np.median(lum[:, :30]))

    assert abs(tilt(out["image"])) < 0.008
    assert tilt(run([])["image"]) > 0.03  # sem o dark da noite B, a rampa fica
