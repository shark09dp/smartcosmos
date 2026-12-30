"""Stretch automático (função de transferência de meios-tons, o mesmo princípio do "STF" do PixInsight) e gravação de
previews JPEG. O dado linear da câmera parece preto na tela: o stretch leva o fundo do céu a ~25% de brilho."""
from pathlib import Path

import numpy as np

from .io import Frame, superpixel_rgb

PREVIEW_SIDE = 1600
THUMB_SIDE = 360


def mtf(m: float, x: np.ndarray) -> np.ndarray:
    """Função de transferência de meios-tons: leva `m` a 0,5, mantendo 0 e 1."""
    return ((m - 1.0) * x) / ((2.0 * m - 1.0) * x - m)


def _stats(ch: np.ndarray) -> tuple[float, float]:
    s = ch[:: max(1, ch.shape[0] // 512), :: max(1, ch.shape[1] // 512)]
    med = float(np.median(s))
    mad = float(np.median(np.abs(s - med))) * 1.4826
    return med, mad


def stf_params(rgb: np.ndarray, target_bg: float = 0.25, shadows_clip: float = -2.8, linked: bool = False) -> list[tuple[float, float]]:
    """(c0, m) por canal: ponto de preto e meio-tom que levam a mediana do fundo a `target_bg`."""
    chans = [rgb[..., i] for i in range(rgb.shape[2])] if rgb.ndim == 3 else [rgb]
    stats = [_stats(c) for c in chans]
    if linked:
        med = float(np.mean([s[0] for s in stats]))
        mad = float(np.mean([s[1] for s in stats]))
        stats = [(med, mad)] * len(chans)
    out = []
    for med, mad in stats:
        c0 = min(max(med + shadows_clip * mad, 0.0), 1.0) if mad > 0 else 0.0
        x = (med - c0) / max(1.0 - c0, 1e-6)
        m = float(mtf(target_bg, np.float64(x))) if 0 < x < 1 else 0.5
        out.append((c0, min(max(m, 1e-4), 0.9999)))
    return out


def apply_stf(rgb: np.ndarray, params: list[tuple[float, float]]) -> np.ndarray:
    out = np.empty_like(rgb, dtype=np.float32)
    if rgb.ndim == 2:
        c0, m = params[0]
        return mtf(m, np.clip((rgb - c0) / max(1 - c0, 1e-6), 0, 1)).astype(np.float32)
    for i, (c0, m) in enumerate(params):
        out[..., i] = mtf(m, np.clip((rgb[..., i] - c0) / max(1 - c0, 1e-6), 0, 1))
    return out


def auto_stretch(rgb: np.ndarray, linked: bool = False, target_bg: float = 0.25) -> np.ndarray:
    return apply_stf(rgb, stf_params(rgb, target_bg=target_bg, linked=linked))


def display_rgb(frame: Frame) -> np.ndarray:
    """Imagem pronta para a tela (meia resolução nos RAW coloridos), com balanço de branco da câmera e stretch."""
    rgb = superpixel_rgb(frame).astype(np.float32, copy=True)
    if not frame.linear:
        return np.clip(rgb, 0, 1)
    wb = frame.meta.get("wb")
    if wb and frame.kind == "cfa":
        rgb *= np.asarray(wb, dtype=np.float32)
        np.clip(rgb, 0, 1, out=rgb)
    return auto_stretch(rgb, linked=frame.kind == "mono")


def to_uint8(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0, 1) * 255.0 + 0.5).astype(np.uint8)


def save_jpeg(img: np.ndarray, path: str | Path, max_side: int, quality: int = 85) -> None:
    from PIL import Image

    arr = to_uint8(img)
    if arr.ndim == 3 and arr.shape[2] == 1:   # câmera mono
        arr = arr[..., 0]
    im = Image.fromarray(arr, "RGB" if arr.ndim == 3 else "L")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=quality, optimize=True)


def save_previews(img: np.ndarray, preview_path: str | Path, thumb_path: str | Path) -> None:
    save_jpeg(img, preview_path, PREVIEW_SIDE)
    save_jpeg(img, thumb_path, THUMB_SIDE, quality=80)
