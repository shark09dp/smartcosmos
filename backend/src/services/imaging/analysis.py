"""Análise do empilhamento (linear): mede o que a imagem tem de problema, para o tratamento recomendado.

Tudo aqui é medida determinística. A escolha dos ajustes fica em services/treatment_advisor.py (sem dependência
científica, testável na API) e a IA só explica esses fatos (services/treatment_knowledge.py monta o contexto técnico).

Medidas:
- gradiente: modelo do fundo (o mesmo do tratamento) -> amplitude em % do céu, lado mais claro e quanto é radial
  (vinheta, que pede flats) ou linear (poluição luminosa, Lua);
- cor: dominante do fundo (R/G e B/G) e excesso de verde no sinal depois da calibração pelas estrelas;
- ruído e sinal: ruído por pixel, relação sinal/ruído do objeto, área com sinal estendido e alcance dinâmico;
- estrelas: quantidade, FWHM (px e ", se a escala for conhecida), alongamento e núcleos saturados;
- defeitos: preto cortado e pixels quentes que sobraram.
"""
from __future__ import annotations

import numpy as np

from . import graxpert
from .metrics import detect, good_stars
from .process import _clipped_median, _sample, background_model, neutralize, star_color_calibration
from .stack import pixel_noise

CELLS = [["canto superior esquerdo", "topo", "canto superior direito"],
         ["lado esquerdo", "centro", "lado direito"],
         ["canto inferior esquerdo", "base", "canto inferior direito"]]


def _round(v, nd=3):
    return None if v is None or not np.isfinite(v) else round(float(v), nd)


def _downscale(img: np.ndarray, side: int = 1600) -> tuple[np.ndarray, float]:
    import cv2

    h, w = img.shape[:2]
    f = min(1.0, side / max(h, w))
    if f >= 1:
        return img, 1.0
    out = cv2.resize(img, (max(1, int(w * f)), max(1, int(h * f))), interpolation=cv2.INTER_AREA)
    return (out[..., None] if out.ndim == 2 else out), f


def _gradient(small: np.ndarray) -> dict:
    model = background_model(small)
    lum = model.mean(axis=2)
    med = float(np.median(lum)) or 1e-9
    amp = (float(np.percentile(lum, 98)) - float(np.percentile(lum, 2))) / med * 100
    h, w = lum.shape
    grid = [[float(lum[i * h // 3:(i + 1) * h // 3, j * w // 3:(j + 1) * w // 3].mean()) for j in range(3)] for i in range(3)]
    bi, bj = np.unravel_index(int(np.argmax(grid)), (3, 3))
    # Parte radial (vinheta): ajuste a + b·r² e quanto da variação ele explica.
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    A = np.column_stack([np.ones(r2.size), r2.ravel()])
    coef, *_ = np.linalg.lstsq(A, lum.ravel(), rcond=None)
    fit = A @ coef
    ss_tot = float(np.sum((lum.ravel() - lum.mean()) ** 2)) or 1e-12
    radial_share = max(0.0, 1 - float(np.sum((lum.ravel() - fit) ** 2)) / ss_tot)
    corners = np.mean([grid[0][0], grid[0][2], grid[2][0], grid[2][2]])
    return {
        "amplitude_pct": _round(amp, 2),
        "brightest_side": CELLS[bi][bj],
        "radial_share": _round(radial_share, 3),
        "vignetting_pct": _round(max(0.0, (1 - corners / max(grid[1][1], 1e-9)) * 100) if coef[1] < 0 else 0.0, 2),
    }


def _signal(lum: np.ndarray, noise: float, bg: float) -> dict:
    from scipy.ndimage import gaussian_filter

    sigma = 8.0
    smooth = gaussian_filter(lum, sigma)
    # Ruído depois do filtro gaussiano cai ~ 1/(2·√π·σ).
    thr = bg + 5 * noise / (2 * np.sqrt(np.pi) * sigma)
    area = float(np.mean(smooth > thr))
    sig = smooth[smooth > thr]
    if sig.size > 100:
        p999, p90 = float(np.percentile(sig, 99.9)), float(np.percentile(sig, 50))
        dyn = (p999 - bg) / max(p90 - bg, 1e-9)
        snr = (float(np.percentile(sig, 50)) - bg) / max(noise, 1e-9)
    else:
        dyn, snr = 1.0, 0.0
    return {"extended_area_pct": _round(area * 100, 2), "dynamic_range": _round(dyn, 2), "object_snr": _round(snr, 2)}


def _stars(img: np.ndarray, scale_arcsec: float | None) -> dict:
    """Estrelas num recorte central em resolução cheia (FWHM não pode ser medido na imagem reduzida)."""
    h, w = img.shape[:2]
    s = 1500
    crop = img[max(0, h // 2 - s // 2):h // 2 + s // 2, max(0, w // 2 - s // 2):w // 2 + s // 2]
    lum = crop.mean(axis=2)
    peak = float(np.percentile(img[::4, ::4].mean(axis=2), 99.999)) or 1.0
    _, bkg, objs, _ = detect(np.ascontiguousarray(lum, dtype=np.float32))
    good = good_stars(objs, 0.9 * peak - float(np.median(bkg.back())))
    area_mp = crop.shape[0] * crop.shape[1] / 1e6
    out: dict = {"count_per_mp": _round(len(objs) / max(area_mp, 1e-6), 1), "fwhm_px": None, "fwhm_arcsec": None, "elongation": None}
    if len(good) >= 5:
        a, b = good["a"], good["b"]
        fwhm = float(np.median(2.3548 * np.sqrt((a * a + b * b) / 2)))
        out["fwhm_px"] = _round(fwhm, 2)
        out["elongation"] = _round(float(np.median(1 - b / a)), 3)
        if scale_arcsec:
            out["fwhm_arcsec"] = _round(fwhm * scale_arcsec, 2)
    sat = img[::2, ::2].max(axis=2) >= 0.98 * float(img[::4, ::4].max())
    out["saturated_pct"] = _round(float(np.mean(sat)) * 100, 4)
    return out


def _hot_pixels(lum: np.ndarray, noise: float) -> float:
    from scipy.ndimage import maximum_filter, median_filter

    s = lum[: min(lum.shape[0], 1500), : min(lum.shape[1], 1500)]
    sig = max(noise, 1e-9)
    diff = s - median_filter(s, size=3)
    ring = np.ones((3, 3), bool)
    ring[1, 1] = False
    neighbor_max = maximum_filter(s, footprint=ring)
    # Pixel isolado: muito acima da mediana local E bem acima do vizinho mais claro (estrela tem vizinhos claros).
    hot = (diff > 10 * sig) & (s - neighbor_max > 6 * sig)
    return float(hot.sum()) / (s.size / 1e6)


def capabilities() -> dict:
    from ...core.license_mode import noncommercial_allowed

    nc = noncommercial_allowed()
    try:
        import bm3d  # noqa: F401

        has_bm3d = nc
    except ImportError:
        has_bm3d = False
    return {"gradient_ai": nc and graxpert.available("bge"), "denoise_ai": nc and graxpert.available("denoise"), "bm3d": has_bm3d}


def analyze(img: np.ndarray, scale_arcsec: float | None = None) -> dict:
    """Medidas do empilhamento linear (H, W, C)."""
    h, w, c = img.shape
    small, f = _downscale(img)
    lum_s = small.mean(axis=2)
    bg_ch = [_clipped_median(_sample(small[..., k]).ravel()) for k in range(c)]
    bg = float(np.mean(bg_ch))
    noise = pixel_noise(img)
    out: dict = {
        "width": w, "height": h, "channels": c,
        "background": _round(bg, 6), "noise": _round(noise, 7),
        "background_snr": _round(bg / max(noise, 1e-9), 1),
        "gradient": _gradient(small),
        "signal": _signal(img.mean(axis=2) if max(h, w) <= 2500 else lum_s, noise if max(h, w) <= 2500 else pixel_noise(small), bg),
        "stars": _stars(img, scale_arcsec),
        "black_clip_pct": _round(float(np.mean(lum_s <= 1e-6)) * 100, 3),
        "hot_pixels_per_mp": _round(_hot_pixels(img.mean(axis=2), noise), 1),
        "scale_arcsec": _round(scale_arcsec, 3) if scale_arcsec else None,
        "fov_deg": [_round(w * scale_arcsec / 3600, 3), _round(h * scale_arcsec / 3600, 3)] if scale_arcsec else None,
        "capabilities": capabilities(),
    }
    if c == 3:
        g = bg_ch[1] or 1e-9
        out["color"] = {"bg_r_over_g": _round(bg_ch[0] / g, 3), "bg_b_over_g": _round(bg_ch[2] / g, 3)}
        neu, nbg = neutralize(small)
        factors = star_color_calibration(neu, nbg)
        cal = neu if not factors else np.clip(nbg.mean() + (neu - nbg.mean()) * np.asarray(factors, np.float32), 0, None)
        from scipy.ndimage import gaussian_filter

        lum_c = gaussian_filter(cal.mean(axis=2), 3)
        thr = float(np.percentile(lum_c, 90))
        sel = lum_c > thr
        rgb = cal[sel] - nbg.mean()
        green = float(np.mean(rgb[:, 1] - (rgb[:, 0] + rgb[:, 2]) / 2) / max(float(np.mean(rgb)), 1e-9)) if sel.any() else 0.0
        out["color"].update({"star_factors": [round(x, 3) for x in factors] if factors else None, "green_excess_pct": _round(green * 100, 2)})
    return out


def analyze_planet(img: np.ndarray, scale_arcsec: float | None = None) -> dict:
    """Planeta: tamanho, pontos estourados, cor e o deslocamento entre os canais (dispersão da atmosfera)."""
    from . import planetary

    h, w, c = img.shape
    out = {"kind": "planet", "width": w, "height": h, "channels": c, "scale_arcsec": scale_arcsec, "fov_deg": None,
           "stars": {}, "signal": {}, "gradient": {}, "astrometry": {}, "planet": None}
    lum = np.ascontiguousarray(img.mean(axis=2), np.float32)
    d = planetary.locate(lum)
    if d is None:
        return out
    _, shifts = planetary.align_channels(img)
    mask = planetary._bright(lum)
    out["planet"] = {"diameter_px": round(d["diameter"], 1), "clipped_pct": round(float(np.mean(lum[mask] >= 0.95)) * 100, 3),
                     "sharpness": round(planetary.detail(lum, mask), 5), "dispersion_px": max(shifts) if shifts else 0.0}
    return out


def analyze_lunar(img: np.ndarray, scale_arcsec: float | None = None) -> dict:
    """Medidas que importam na Lua (linear): tamanho, fase, cor, pontos estourados e nitidez."""
    from . import lunar

    h, w, c = img.shape
    lum = np.ascontiguousarray(img.mean(axis=2), np.float32)
    out = {"kind": "lunar", "width": w, "height": h, "channels": c, "scale_arcsec": scale_arcsec,
           "fov_deg": [round(w * scale_arcsec / 3600, 3), round(h * scale_arcsec / 3600, 3)] if scale_arcsec else None,
           "stars": {}, "signal": {}, "gradient": {}, "astrometry": {}}
    d = lunar.find_disk(lum)
    if d is None:
        out["moon"] = None
        return out
    m = lunar.lit_mask(lum, d["cx"], d["cy"], d["r"])
    med = np.median(img[m], axis=0)
    out["moon"] = {
        "radius_px": round(d["r"], 1), "lit_pct": d["lit_pct"], "clipped_pct": round(float(np.mean(lum[m] >= 0.95)) * 100, 3),
        "sharpness": round(lunar.sharpness(lum, m), 5),
        "contrast": round(float(np.percentile(lum[m], 95) / max(float(np.percentile(lum[m], 5)), 1e-6)), 2),
        "color_cast_pct": round(float(np.max(np.abs(med / med.mean() - 1))) * 100, 1) if c == 3 else 0.0,
    }
    return out
