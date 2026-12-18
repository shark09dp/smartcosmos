"""Medição determinística de um frame: estrelas (SEP, o Source Extractor em biblioteca), foco, rastro, fundo e ruído.

Os números alimentam o diagnóstico da sessão (services/frames/diagnosis.py) e, depois, o Copiloto IA, que só reescreve
esses fatos. Medidas em pixels do SENSOR (a luminância de um RAW colorido é medida em blocos 2x2 e convertida).
"""
import math

import numpy as np

from .io import Frame, luminance

MAX_STARS_FOR_STATS = 400
SATURATION = 0.95


def detect(lum: np.ndarray, thresh_sigma: float = 5.0):
    """Fundo, lista de estrelas (array estruturado do SEP) e ruído global. Fonte demais (nebulosa brilhante): sobe o limiar."""
    import sep

    data = np.ascontiguousarray(lum, dtype=np.float32)
    bkg = sep.Background(data, bw=64, bh=64, fw=3, fh=3)
    sub = data - bkg.back()
    rms = float(bkg.globalrms) or 1e-6
    sep.set_extract_pixstack(2_000_000)
    sep.set_sub_object_limit(4096)
    for t in (thresh_sigma, thresh_sigma * 2, thresh_sigma * 4):
        try:
            objs = sep.extract(sub, t, err=rms, minarea=5, deblend_cont=0.005)
            break
        except Exception:  # "internal pixel buffer full" / limite de objetos
            continue
    else:
        objs = np.zeros(0, dtype=[("x", "f8"), ("y", "f8"), ("a", "f8"), ("b", "f8"), ("theta", "f8"), ("flux", "f8"), ("peak", "f8"), ("flag", "i4")])
    return sub, bkg, objs, rms


def good_stars(objs, sub_peak_limit: float) -> np.ndarray:
    """Estrelas boas para medir: sem bandeira do SEP, não saturadas, formato razoável, as mais brilhantes primeiro."""
    if len(objs) == 0:
        return objs
    ok = (objs["flag"] == 0) & (objs["peak"] < sub_peak_limit) & (objs["a"] > 0.3) & (objs["b"] > 0.3) & (objs["a"] < 30)
    sel = objs[ok]
    return sel[np.argsort(sel["flux"])[::-1][:MAX_STARS_FOR_STATS]]


def _round(v, nd=3):
    return None if v is None or not math.isfinite(v) else round(float(v), nd)


def measure_light(frame: Frame) -> dict:
    import sep

    lum, scale = luminance(frame)
    sub, bkg, objs, rms = detect(lum)
    back = bkg.back()
    stars = good_stars(objs, SATURATION - float(np.median(back)))
    out = {
        "stars": int(len(objs)),
        "background": _round(float(np.median(back)), 5),
        "noise": _round(rms, 6),
        "saturated_pct": _round(float(np.mean(lum >= SATURATION)) * 100, 4),
        "scale": scale,
        "hfr_px": None, "fwhm_px": None, "eccentricity": None, "elongation_deg": None, "star_snr": None,
    }
    if len(stars) >= 3:
        r, flag = sep.flux_radius(sub, stars["x"], stars["y"], 6.0 * stars["a"], 0.5, normflux=stars["flux"], subpix=5)
        r = r[(flag == 0) & np.isfinite(r) & (r > 0)]
        a, b = stars["a"], stars["b"]
        fwhm = 2.3548 * np.sqrt((a * a + b * b) / 2.0)
        ecc = np.sqrt(np.clip(1.0 - (b / a) ** 2, 0.0, 1.0))
        theta = stars["theta"]
        # Direção média do alongamento (ângulo dobrado: 0° e 180° são a mesma direção).
        ang = 0.5 * math.degrees(math.atan2(float(np.mean(np.sin(2 * theta))), float(np.mean(np.cos(2 * theta)))))
        out.update({
            "hfr_px": _round(float(np.median(r)) * scale, 2) if len(r) else None,
            "fwhm_px": _round(float(np.median(fwhm)) * scale, 2),
            "eccentricity": _round(float(np.median(ecc)), 3),
            "elongation_deg": _round(ang, 1),
            "star_snr": _round(float(np.median(stars["peak"])) / rms, 1),
        })
    return out


def measure_calibration(frame: Frame) -> dict:
    """Dark, flat e bias: só estatística (média, mediana, desvio e saturação)."""
    d = frame.data
    sample = d[::4, ::4] if d.ndim == 2 else d[::4, ::4].mean(axis=2)
    return {
        "mean": _round(float(np.mean(sample)), 6),
        "median": _round(float(np.median(sample)), 6),
        "std": _round(float(np.std(sample)), 6),
        "max": _round(float(np.max(sample)), 6),
        "saturated_pct": _round(float(np.mean(sample >= SATURATION)) * 100, 4),
    }
