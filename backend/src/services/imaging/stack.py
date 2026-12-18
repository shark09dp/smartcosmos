"""Empilhamento (fila heavy): masters de calibração, calibração, debayer, alinhamento e integração com rejeição.

Ordem, como nos programas clássicos (DSS, Siril):
1. masters por mediana: bias, dark e flat (o flat menos o bias, normalizado por canal do Bayer);
2. cada light: (light - dark ou bias) / flat, ainda no mosaico Bayer; depois debayer bilinear;
3. alinhamento por triângulos de estrelas (astroalign) com o melhor frame como referência; transformação de
   similaridade (translação, rotação e escala) aplicada com OpenCV;
4. integração em DUAS passadas (cabe em memória com qualquer número de frames):
   passada 1: média e desvio por pixel (Welford), com o fundo de cada frame igualado ao da referência;
   passada 2: média só dos valores dentro de [média - k·σ, média + k·σ] (tira satélite, avião, pixel quente);
5. corte das bordas que nem todos os frames cobrem.

Os masters por mediana usam um arquivo mapeado em disco no rascunho do job, então também não estouram a memória.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .io import Frame, read_frame
from .metrics import detect, good_stars

Progress = Callable[[str, float], None]
ALIGN_STARS = 120
MIN_REJECTION_FRAMES = 5


class StackError(ValueError):
    pass


@dataclass
class StackInputs:
    lights: list[tuple[str, Path]]           # (id, caminho), o primeiro é a referência
    darks: list[Path] = field(default_factory=list)
    flats: list[Path] = field(default_factory=list)
    bias: list[Path] = field(default_factory=list)
    sigma_low: float = 3.0
    sigma_high: float = 3.0
    rejection: bool = True


# ------------------------------------------------------------------ debayer

_K_RB = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=np.float32) / 4.0
_K_G = np.array([[0, 1, 0], [1, 4, 1], [0, 1, 0]], dtype=np.float32) / 4.0


def cfa_masks(shape: tuple[int, int], pattern: str) -> dict[str, np.ndarray]:
    h, w = shape
    masks = {c: np.zeros((h, w), dtype=np.float32) for c in "RGB"}
    for (r, c), color in zip([(0, 0), (0, 1), (1, 0), (1, 1)], pattern):
        masks[color][r::2, c::2] = 1.0
    return masks


def debayer(cfa: np.ndarray, pattern: str) -> np.ndarray:
    """Interpolação bilinear por convolução: exata nas posições medidas, média dos vizinhos nas outras."""
    import cv2

    masks = cfa_masks(cfa.shape, pattern)
    out = np.empty((*cfa.shape, 3), dtype=np.float32)
    for i, color in enumerate("RGB"):
        k = _K_G if color == "G" else _K_RB
        out[..., i] = cv2.filter2D(cfa * masks[color], -1, k, borderType=cv2.BORDER_REFLECT_101)
    return out


def to_rgb(frame: Frame) -> np.ndarray:
    """(H, W, C): C = 3 (cor) ou 1 (mono)."""
    if frame.kind == "cfa":
        return debayer(frame.data, frame.pattern)
    if frame.kind == "mono":
        return frame.data[..., None]
    return frame.data


# ------------------------------------------------------------------ masters

def _median_combine(paths: list[Path], work: Path, name: str, prep: Callable[[np.ndarray], np.ndarray] | None = None) -> tuple[np.ndarray, Frame]:
    first = read_frame(paths[0])
    shape = first.data.shape
    mm = np.lib.format.open_memmap(work / f"{name}.npy", mode="w+", dtype=np.float32, shape=(len(paths), *shape))
    for i, p in enumerate(paths):
        f = first if i == 0 else read_frame(p)
        if f.data.shape != shape:
            raise StackError(f"Os arquivos de {LABELS[name]} têm tamanhos diferentes ({f.data.shape} e {shape}): são de câmeras ou modos diferentes?")
        mm[i] = prep(f.data) if prep else f.data
    mm.flush()
    out = np.empty(shape, dtype=np.float32)
    rows = max(1, int(64_000_000 // max(1, len(paths) * int(np.prod(shape[1:])) * 4)))
    for r in range(0, shape[0], rows):
        out[r:r + rows] = np.median(mm[:, r:r + rows], axis=0)
    del mm
    (work / f"{name}.npy").unlink(missing_ok=True)
    return out, first


LABELS = {"bias": "bias", "dark": "darks", "flat": "flats"}


def build_masters(inp: StackInputs, work: Path) -> dict:
    masters: dict = {}
    if inp.bias:
        masters["bias"], _ = _median_combine(inp.bias, work, "bias")
    if inp.darks:
        masters["dark"], _ = _median_combine(inp.darks, work, "dark")
    if inp.flats:
        offset = masters.get("bias")
        flat, f0 = _median_combine(inp.flats, work, "flat", (lambda d: d - offset) if offset is not None else None)
        if f0.kind == "cfa":
            # Cada posição do Bayer (R, G1, G2, B) normalizada pela própria mediana: o flat não muda a cor.
            for r, c in [(0, 0), (0, 1), (1, 0), (1, 1)]:
                flat[r::2, c::2] /= float(np.median(flat[r::2, c::2])) or 1.0
        elif flat.ndim == 3:
            for i in range(flat.shape[2]):
                flat[..., i] /= float(np.median(flat[..., i])) or 1.0
        else:
            flat /= float(np.median(flat)) or 1.0
        masters["flat"] = np.clip(flat, 0.05, None)
    return masters


def calibrate(frame: Frame, masters: dict) -> Frame:
    d = frame.data
    for key in ("dark", "bias", "flat"):
        m = masters.get(key)
        if m is not None and m.shape != d.shape:
            raise StackError(f"O master de {LABELS[key]} tem tamanho {m.shape}, diferente dos lights {d.shape}. São da mesma câmera e no mesmo modo?")
    d = d.astype(np.float32, copy=True)
    if "dark" in masters:
        d -= masters["dark"]
    elif "bias" in masters:
        d -= masters["bias"]
    if "flat" in masters:
        d /= masters["flat"]
    np.clip(d, 0.0, None, out=d)
    return Frame(d, frame.kind, frame.pattern, frame.linear, frame.meta)


# ------------------------------------------------------------------ alinhamento

def star_points(rgb: np.ndarray) -> np.ndarray:
    lum = rgb.mean(axis=2) if rgb.shape[2] > 1 else rgb[..., 0]
    sub, bkg, objs, _ = detect(lum)
    stars = good_stars(objs, 0.95 - float(np.median(bkg.back())))
    return np.column_stack([stars["x"], stars["y"]])[:ALIGN_STARS] if len(stars) else np.zeros((0, 2))


def find_transform(src_pts: np.ndarray, ref_pts: np.ndarray) -> np.ndarray:
    """Matriz 2x3 que leva o frame até a referência. Levanta StackError se não achar correspondência."""
    import astroalign

    if len(src_pts) < 3 or len(ref_pts) < 3:
        raise StackError("estrelas insuficientes para alinhar")
    try:
        transform, _ = astroalign.find_transform(src_pts, ref_pts, max_control_points=50)
    except Exception as exc:  # MaxIterError, TooFewStarsError
        raise StackError("não encontrou o mesmo padrão de estrelas da referência") from exc
    return np.asarray(transform.params[:2], dtype=np.float64)


def warp(rgb: np.ndarray, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    import cv2

    h, w = rgb.shape[:2]
    out = np.empty_like(rgb)
    for i in range(rgb.shape[2]):
        out[..., i] = cv2.warpAffine(rgb[..., i], matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    valid = cv2.warpAffine(np.ones((h, w), np.float32), matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 0.999
    np.clip(out, 0.0, None, out=out)
    return out, valid


def _channel_medians(rgb: np.ndarray, valid: np.ndarray) -> np.ndarray:
    step = max(1, min(rgb.shape[:2]) // 400)
    s, v = rgb[::step, ::step], valid[::step, ::step]
    return np.array([float(np.median(s[..., i][v])) if v.any() else 0.0 for i in range(rgb.shape[2])], dtype=np.float32)


# ------------------------------------------------------------------ integração

def stack(inp: StackInputs, work: Path, progress: Progress) -> dict:
    """Empilha e devolve {"image": (H, W, C) float32, "used": [...], "dropped": [...], ...}."""
    if len(inp.lights) < 2:
        raise StackError("São precisos pelo menos 2 lights aceitos para empilhar.")
    progress("Montando os masters de calibração", 0.02)
    masters = build_masters(inp, work)

    def prepared(path: Path) -> tuple[np.ndarray, Frame]:
        f = calibrate(read_frame(path), masters)
        rgb = to_rgb(f)
        wb = f.meta.get("wb")
        if wb and f.kind == "cfa":
            rgb *= np.asarray(wb, dtype=np.float32)
        return rgb, f

    ref_id, ref_path = inp.lights[0]
    ref_rgb, ref_frame = prepared(ref_path)
    ref_pts = star_points(ref_rgb)
    if len(ref_pts) < 3:
        raise StackError("A referência (melhor frame) não tem estrelas suficientes para alinhar.")
    shape = ref_rgb.shape
    ref_valid = np.ones(shape[:2], bool)
    ref_med = _channel_medians(ref_rgb, ref_valid)

    n = len(inp.lights)
    count = np.zeros(shape, dtype=np.uint16)
    mean = np.zeros(shape, dtype=np.float32)
    m2 = np.zeros(shape, dtype=np.float32)
    transforms: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    dropped: list[dict] = []

    def accumulate(img: np.ndarray, valid: np.ndarray) -> None:
        v = np.broadcast_to(valid[..., None], shape)
        count[v] += 1
        c = count.astype(np.float32)
        delta = np.where(v, img - mean, 0.0)
        mean[...] += np.where(v, delta / np.maximum(c, 1.0), 0.0)
        m2[...] += np.where(v, delta * (img - mean), 0.0)

    # Passada 1: alinha, iguala o fundo, acumula média e variância.
    for i, (fid, path) in enumerate(inp.lights):
        progress(f"Alinhando e somando ({i + 1}/{n})", 0.1 + 0.5 * i / n)
        if i == 0:
            img, valid, matrix = ref_rgb, ref_valid, np.array([[1, 0, 0], [0, 1, 0]], np.float64)
        else:
            try:
                rgb, _ = prepared(path)
                if rgb.shape != shape:
                    raise StackError("tamanho diferente da referência")
                matrix = find_transform(star_points(rgb), ref_pts)
                img, valid = warp(rgb, matrix)
            except StackError as exc:
                dropped.append({"id": fid, "reason": str(exc)})
                continue
        offset = ref_med - _channel_medians(img, valid)
        img = img + offset
        transforms[fid] = (matrix, offset)
        accumulate(img, valid)

    used = [fid for fid, _ in inp.lights if fid in transforms]
    if len(used) < 2:
        raise StackError("Menos de 2 frames puderam ser alinhados: confira se são do mesmo alvo e têm estrelas nítidas.")

    std = np.sqrt(m2 / np.maximum(count.astype(np.float32) - 1.0, 1.0))
    del m2
    result = mean
    rejected_pct = 0.0
    if inp.rejection and len(used) >= MIN_REJECTION_FRAMES:
        lo, hi = mean - inp.sigma_low * std, mean + inp.sigma_high * std
        total = np.zeros(shape, dtype=np.float32)
        kept = np.zeros(shape, dtype=np.uint16)
        for i, (fid, path) in enumerate(inp.lights):
            if fid not in transforms:
                continue
            progress(f"Rejeitando satélites e ruído ({i + 1}/{n})", 0.6 + 0.35 * i / n)
            matrix, offset = transforms[fid]
            if fid == ref_id:
                img, valid = ref_rgb, ref_valid
            else:
                rgb, _ = prepared(path)
                img, valid = warp(rgb, matrix)
            img = img + offset
            ok = np.broadcast_to(valid[..., None], shape) & (img >= lo) & (img <= hi)
            total[ok] += img[ok]
            kept[ok] += 1
        result = np.where(kept > 0, total / np.maximum(kept, 1), mean).astype(np.float32)
        rejected_pct = float(1.0 - kept.sum() / max(1, int(count.sum()))) * 100
        del total, kept, lo, hi

    progress("Cortando as bordas", 0.96)
    coverage = count[..., 0] >= max(1, int(0.9 * len(used)))
    rows = np.where(coverage.mean(axis=1) > 0.99)[0]
    cols = np.where(coverage.mean(axis=0) > 0.99)[0]
    if len(rows) > 10 and len(cols) > 10:
        result = result[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    result = np.ascontiguousarray(np.clip(result, 0.0, None), dtype=np.float32)

    noise_ref = float(np.median(np.abs(ref_rgb[::4, ::4] - np.median(ref_rgb[::4, ::4])))) or 1e-9
    noise_stack = float(np.median(np.abs(result[::4, ::4] - np.median(result[::4, ::4])))) or 1e-9
    return {
        "image": result,
        "used": used,
        "dropped": dropped,
        "reference_id": ref_id,
        "rejected_pct": round(rejected_pct, 3),
        "masters": {k: True for k in masters},
        "noise_gain": round(noise_ref / noise_stack, 2),
        "white_balance": ref_frame.meta.get("wb"),
    }


def save_fits(img: np.ndarray, path: Path, header: dict) -> None:
    from astropy.io import fits

    data = img[..., 0] if img.shape[2] == 1 else np.moveaxis(img, -1, 0)
    hdu = fits.PrimaryHDU(data.astype(np.float32))
    for k, v in header.items():
        hdu.header[k] = v
    path.parent.mkdir(parents=True, exist_ok=True)
    hdu.writeto(path, overwrite=True)


def load_fits(path: Path) -> np.ndarray:
    from astropy.io import fits

    with fits.open(path, memmap=False) as hdul:
        data = np.asarray(hdul[0].data, dtype=np.float32)
    return data[..., None] if data.ndim == 2 else np.ascontiguousarray(np.moveaxis(data, 0, -1))
