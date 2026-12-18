"""Tratamento "Auto-Cosmos": do empilhamento linear à imagem final, em passos fixos e explicáveis.

1. corte das bordas;
2. remoção do gradiente (poluição luminosa, Lua, vinheta que sobrou): por amostras do fundo e polinômio de grau 2
   ("auto"), ou pelo modelo do GraXpert ("ai", só em modo personal e com o modelo instalado);
3. neutralização do fundo (céu cinza, sem cor);
4. calibração de cor pelas estrelas (a média das estrelas vira branca);
5. stretch: arcsinh, que preserva a cor das estrelas, e depois ponto de preto e meio-tom com o fundo num nível fixo;
6. redução de ruído: wavelet (padrão), BM3D ou IA do GraXpert (estes dois de uso não comercial);
7. contraste (curva em S suave) e saturação.

O mesmo código gera o preview (imagem reduzida, fila light) e a versão final (resolução cheia, fila heavy).
"""
from collections.abc import Callable

import numpy as np

from ..imaging_options import PRESET_LABELS, PRESETS, resolve_params  # noqa: F401 (reexportados)
from . import graxpert
from .stretch import apply_stf, mtf

Progress = Callable[[str, float], None]

def _sample(img: np.ndarray, target: int = 600) -> np.ndarray:
    step = max(1, max(img.shape[:2]) // target)
    return img[::step, ::step]


def _clipped_median(x: np.ndarray, sigma: float = 2.5, iters: int = 3) -> float:
    x = x[np.isfinite(x)]
    for _ in range(iters):
        if x.size < 10:
            break
        med = np.median(x)
        mad = np.median(np.abs(x - med)) * 1.4826 or 1e-9
        x = x[np.abs(x - med) < sigma * mad]
    return float(np.median(x)) if x.size else 0.0


# ------------------------------------------------------------------ passos

def crop(img: np.ndarray, pct: float) -> np.ndarray:
    if pct <= 0:
        return img
    h, w = img.shape[:2]
    dy, dx = int(h * pct / 100), int(w * pct / 100)
    return img[dy:h - dy or h, dx:w - dx or w]


def background_model(img: np.ndarray, grid: int = 24) -> np.ndarray:
    """Fundo estimado: mediana robusta em caixas, descartando caixas com objeto (nebulosa, galáxia, Via Láctea densa),
    e superfície polinomial de grau 2 ajustada com rejeição de resíduos. Grau 2 não "come" objetos grandes."""
    h, w, c = img.shape
    gy, gx = grid, max(4, int(round(grid * w / h)))
    ys = np.linspace(0, h, gy + 1).astype(int)
    xs = np.linspace(0, w, gx + 1).astype(int)
    pts, vals = [], []
    for i in range(gy):
        for j in range(gx):
            box = img[ys[i]:ys[i + 1], xs[j]:xs[j + 1]]
            if box.size == 0:
                continue
            sub = _sample(box, 40)
            pts.append(((ys[i] + ys[i + 1]) / 2 / h, (xs[j] + xs[j + 1]) / 2 / w))
            vals.append([_clipped_median(sub[..., k].ravel()) for k in range(c)])
    p = np.asarray(pts)
    v = np.asarray(vals)
    lum = v.mean(axis=1)
    med = np.median(lum)
    mad = np.median(np.abs(lum - med)) * 1.4826 or 1e-9
    keep = lum < med + 1.5 * mad

    def design(y, x):
        return np.column_stack([np.ones_like(y), x, y, x * x, x * y, y * y])

    model = np.empty_like(img)
    yy, xx = np.mgrid[0:h, 0:w]
    yy = (yy.astype(np.float32) + 0.5) / h
    xx = (xx.astype(np.float32) + 0.5) / w
    for k in range(c):
        sel = keep.copy()
        coef = None
        for _ in range(3):
            if sel.sum() < 8:
                break
            A = design(p[sel, 0], p[sel, 1])
            coef, *_ = np.linalg.lstsq(A, v[sel, k], rcond=None)
            res = v[:, k] - design(p[:, 0], p[:, 1]) @ coef
            s = np.median(np.abs(res[sel])) * 1.4826 or 1e-9
            sel = keep & (np.abs(res) < 2.5 * s)
        if coef is None:
            model[..., k] = np.median(v[:, k])
            continue
        model[..., k] = (coef[0] + coef[1] * xx + coef[2] * yy + coef[3] * xx * xx + coef[4] * xx * yy + coef[5] * yy * yy)
    return model


def remove_gradient(img: np.ndarray, method: str, strength: float) -> tuple[np.ndarray, str]:
    if method == "none" or strength <= 0:
        return img, "none"
    used = "auto"
    if method == "ai" and graxpert.available("bge"):
        model, used = graxpert.background(img), "ai"
    else:
        model = background_model(img)
    pedestal = model.reshape(-1, img.shape[2]).min(axis=0)
    out = img - strength * (model - pedestal)
    return np.clip(out, 0, None), used


def neutralize(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    s = _sample(img)
    bg = np.array([_clipped_median(s[..., k].ravel()) for k in range(img.shape[2])], dtype=np.float32)
    out = img - bg + bg.mean()
    return np.clip(out, 0, None), bg


def star_color_calibration(img: np.ndarray, bg: np.ndarray) -> list[float] | None:
    """Fator por canal para a mediana das estrelas virar branca. Devolve None se não houver estrelas suficientes."""
    if img.shape[2] != 3:
        return None
    import sep

    from .metrics import detect, good_stars

    lum = np.ascontiguousarray(img.mean(axis=2), dtype=np.float32)
    _, bkg, objs, _ = detect(lum)
    stars = good_stars(objs, 0.9 - float(np.median(bkg.back())))
    if len(stars) < 20:
        return None
    r = np.clip(2.5 * stars["a"], 2.0, 12.0)
    flux = []
    for k in range(3):
        ch = np.ascontiguousarray(img[..., k] - bg.mean(), dtype=np.float32)
        f, _, _ = sep.sum_circle(ch, stars["x"], stars["y"], r)
        flux.append(f)
    flux = np.asarray(flux)
    ok = np.all(flux > 0, axis=0)
    if ok.sum() < 15:
        return None
    ratios = np.median(flux[:, ok] / flux[1, ok], axis=1)
    factors = (1.0 / np.clip(ratios, 0.2, 5.0)).astype(np.float32)
    return [float(x) for x in factors]


def stretch(img: np.ndarray, strength: float, background_level: float) -> np.ndarray:
    """arcsinh (cor preservada) + ponto de preto e meio-tom ligados nos três canais."""
    s = _sample(img)
    lum_s = s.mean(axis=2)
    bg = _clipped_median(lum_s.ravel())
    noise = np.median(np.abs(lum_s - bg)) * 1.4826 or 1e-6
    black = max(0.0, bg - 2.8 * noise)
    x = np.clip((img - black) / max(1.0 - black, 1e-6), 0, None)
    beta = 10 ** (1.0 + 2.5 * float(np.clip(strength, 0, 1)))
    lum = x.mean(axis=2, keepdims=True)
    lum_safe = np.maximum(lum, 1e-9)
    stretched = np.arcsinh(beta * lum) / np.arcsinh(beta)
    x = x * (stretched / lum_safe)
    peak = float(np.percentile(_sample(x).max(axis=2), 99.995)) or 1.0
    x = np.clip(x / max(peak, 1e-6), 0, 1)
    # Fundo no nível pedido.
    s2 = _sample(x).mean(axis=2)
    bg2 = _clipped_median(s2.ravel())
    noise2 = np.median(np.abs(s2 - bg2)) * 1.4826
    c0 = max(0.0, bg2 - 2.5 * noise2)
    xb = (bg2 - c0) / max(1 - c0, 1e-6)
    m = float(mtf(background_level, np.float64(xb))) if 0 < xb < 1 else 0.5
    return apply_stf(x, [(c0, min(max(m, 1e-4), 0.9999))] * x.shape[2])


def denoise(img: np.ndarray, method: str, strength: float) -> tuple[np.ndarray, str]:
    if method == "none" or strength <= 0:
        return img, "none"
    used = method
    if method == "ai" and graxpert.available("denoise"):
        den = graxpert.denoise(img)
    elif method == "bm3d" and _bm3d_available():
        import bm3d

        from ...core.license_mode import require_noncommercial

        require_noncommercial("bm3d")
        sigma = _noise_sigma(img)
        if img.shape[2] == 3:
            den = bm3d.bm3d_rgb(img, sigma_psd=sigma).astype(np.float32)
        else:
            den = bm3d.bm3d(img[..., 0], sigma_psd=sigma).astype(np.float32)[..., None]
    else:
        from skimage.restoration import denoise_wavelet

        used = "wavelet"
        den = denoise_wavelet(img, channel_axis=-1, convert2ycbcr=img.shape[2] == 3, method="BayesShrink",
                              mode="soft", rescale_sigma=True).astype(np.float32)
    s = float(np.clip(strength, 0, 1))
    return np.clip(img * (1 - s) + den * s, 0, 1), used


def _bm3d_available() -> bool:
    from ...core.license_mode import noncommercial_allowed

    if not noncommercial_allowed():
        return False
    try:
        import bm3d  # noqa: F401
    except ImportError:
        return False
    return True


def _noise_sigma(img: np.ndarray) -> float:
    from skimage.restoration import estimate_sigma

    return float(np.mean(estimate_sigma(_sample(img, 1200), channel_axis=-1, average_sigmas=False)))


def contrast(img: np.ndarray, amount: float) -> np.ndarray:
    if amount <= 0:
        return img
    smooth = img * img * (3 - 2 * img)
    return np.clip((1 - amount) * img + amount * smooth, 0, 1)


def saturate(img: np.ndarray, amount: float) -> np.ndarray:
    if img.shape[2] != 3 or abs(amount - 1) < 1e-3:
        return img
    lum = img.mean(axis=2, keepdims=True)
    return np.clip(lum + (img - lum) * amount, 0, 1)


# ------------------------------------------------------------------ pipeline

def run(img: np.ndarray, params: dict, progress: Progress | None = None) -> tuple[np.ndarray, dict]:
    """`img`: empilhamento linear (H, W, C). Devolve a imagem final em [0, 1] e o relatório de cada passo."""
    p = progress or (lambda _s, _f: None)
    report: dict = {}
    p("Cortando as bordas", 0.05)
    x = crop(img.astype(np.float32), float(params["crop_pct"]))
    p("Removendo o gradiente", 0.15)
    x, report["gradient"] = remove_gradient(x, params["gradient"], float(params["gradient_strength"]))
    p("Neutralizando o fundo", 0.35)
    x, bg = neutralize(x)
    report["color_factors"] = None
    if params["color_calibration"]:
        p("Calibrando a cor pelas estrelas", 0.4)
        factors = star_color_calibration(x, bg)
        if factors:
            x = np.clip(bg.mean() + (x - bg.mean()) * np.asarray(factors, np.float32), 0, None)
            report["color_factors"] = [round(f, 3) for f in factors]
    p("Esticando (stretch)", 0.55)
    x = stretch(x, float(params["stretch"]), float(params["background_level"]))
    p("Reduzindo o ruído", 0.7)
    x, report["denoise"] = denoise(x, params["denoise"], float(params["denoise_strength"]))
    p("Contraste e saturação", 0.92)
    x = saturate(contrast(x, float(params["contrast"])), float(params["saturation"]))
    return x.astype(np.float32), report


def downscale(img: np.ndarray, max_side: int) -> np.ndarray:
    import cv2

    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1:
        return img
    size = (max(1, int(w * scale)), max(1, int(h * scale)))
    out = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
    return out[..., None] if out.ndim == 2 else out


def export(img: np.ndarray, fmt: str, path, header: dict | None = None) -> None:
    """Grava a imagem final: jpg (8 bits), png (16 bits), tiff (16 bits) ou fits (32 bits)."""
    from pathlib import Path

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = img if img.shape[2] == 3 else img[..., 0]
    if fmt == "jpg":
        from .stretch import save_jpeg

        save_jpeg(rgb if rgb.ndim == 3 else np.dstack([rgb] * 3), path, max_side=100_000, quality=95)
    elif fmt == "png":
        import cv2

        arr = (np.clip(rgb, 0, 1) * 65535 + 0.5).astype(np.uint16)
        cv2.imwrite(str(path), arr[..., ::-1] if arr.ndim == 3 else arr)
    elif fmt == "tiff":
        import tifffile

        arr = (np.clip(rgb, 0, 1) * 65535 + 0.5).astype(np.uint16)
        tifffile.imwrite(str(path), arr, photometric="rgb" if arr.ndim == 3 else "minisblack", compression="zlib")
    elif fmt == "fits":
        from .stack import save_fits

        save_fits(img, path, header or {})
    else:
        raise ValueError(f"formato desconhecido: {fmt}")
