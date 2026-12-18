"""Empilhamento (fila heavy): masters de calibração, calibração, debayer, alinhamento e integração com rejeição.

Ordem, como nos programas clássicos (DSS, Siril):
1. masters por mediana: bias, dark e flat (o flat menos o bias, normalizado por canal do Bayer);
2. cada light: (light - dark ou bias) / flat, ainda no mosaico Bayer; depois debayer bilinear;
3. alinhamento por triângulos de estrelas (astroalign) com o melhor frame como referência; transformação de
   similaridade (translação, rotação e escala) aplicada com OpenCV;
4. integração: os frames alinhados (fundo igualado ao da referência) vão para um arquivo em disco (float16) e são
   integrados por blocos de linhas, então cabe em memória com qualquer número de frames. Com 5 ou mais frames, cada
   pixel fora de [mediana - k·σ, mediana + k·σ] (σ pelo MAD) é ignorado: tira satélite, avião e pixel quente sem que o
   próprio outlier "puxe" o centro ou infle o desvio, o que acontece com média e desvio padrão em poucos frames;
5. corte das bordas que nem todos os frames cobrem.

Os masters por mediana e o cubo alinhado usam arquivos mapeados em disco no rascunho do job (apagados no fim).
"""
import shutil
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
    frame_bytes = int(np.prod(shape)) * 2
    need = frame_bytes * n + 512 * 1024 * 1024
    free = shutil.disk_usage(work).free
    if free < need:
        raise StackError(f"Pouco espaço em disco para empilhar {n} frames (precisa de ~{need / 1e9:.1f} GB livres no volume, há {free / 1e9:.1f} GB).")
    # Frames alinhados num arquivo em disco (float16: ~0,05% de precisão relativa, bem abaixo do ruído de um frame).
    # Fora da área coberta pelo frame: NaN, que a integração ignora.
    cube = np.lib.format.open_memmap(work / "aligned.npy", mode="w+", dtype=np.float16, shape=(n, *shape))
    used: list[str] = []
    dropped: list[dict] = []

    for i, (fid, path) in enumerate(inp.lights):
        progress(f"Alinhando ({i + 1}/{n})", 0.1 + 0.55 * i / n)
        if i == 0:
            img, valid = ref_rgb, ref_valid
        else:
            try:
                rgb, _ = prepared(path)
                if rgb.shape != shape:
                    raise StackError("tamanho diferente da referência")
                img, valid = warp(rgb, find_transform(star_points(rgb), ref_pts))
            except StackError as exc:
                dropped.append({"id": fid, "reason": str(exc)})
                continue
        img = img + (ref_med - _channel_medians(img, valid))  # fundo igualado ao da referência
        img[~valid] = np.nan
        cube[len(used)] = img.astype(np.float16)
        used.append(fid)

    if len(used) < 2:
        raise StackError("Menos de 2 frames puderam ser alinhados: confira se são do mesmo alvo e têm estrelas nítidas.")
    k = len(used)
    reject = inp.rejection and k >= MIN_REJECTION_FRAMES
    result = np.empty(shape, dtype=np.float32)
    count = np.empty(shape[:2], dtype=np.uint16)
    rejected = 0
    total = 0
    row_bytes = k * int(np.prod(shape[1:])) * 4
    rows_per_chunk = max(1, int(256 * 1024 * 1024 // max(row_bytes, 1)))
    for r0 in range(0, shape[0], rows_per_chunk):
        progress("Integrando com rejeição" if reject else "Integrando", 0.65 + 0.3 * r0 / shape[0])
        block = np.asarray(cube[:k, r0:r0 + rows_per_chunk], dtype=np.float32)
        finite = np.isfinite(block)
        count[r0:r0 + rows_per_chunk] = finite[..., 0].sum(axis=0)
        if reject:
            # Centro e escala robustos (mediana e MAD): o próprio satélite não "puxa" a média nem infla o desvio.
            with np.errstate(all="ignore"):
                med = np.nanmedian(block, axis=0)
                sigma = 1.4826 * np.nanmedian(np.abs(block - med), axis=0)
                sigma = np.maximum(sigma, 1e-6)
                dev = (block - med) / sigma
                keep = finite & (dev >= -inp.sigma_low) & (dev <= inp.sigma_high)
            rejected += int(finite.sum() - keep.sum())
            total += int(finite.sum())
            block = np.where(keep, block, np.nan)
        with np.errstate(all="ignore"):
            out = np.nanmean(block, axis=0)
        result[r0:r0 + rows_per_chunk] = np.nan_to_num(out, nan=0.0)
        del block, finite
    del cube
    (work / "aligned.npy").unlink(missing_ok=True)

    progress("Cortando as bordas", 0.96)
    coverage = count >= max(1, int(0.9 * k))
    rows = np.where(coverage.mean(axis=1) > 0.99)[0]
    cols = np.where(coverage.mean(axis=0) > 0.99)[0]
    if len(rows) > 10 and len(cols) > 10:
        result = result[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        ref_crop = ref_rgb[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    else:
        ref_crop = ref_rgb
    result = np.ascontiguousarray(np.clip(result, 0.0, None), dtype=np.float32)
    return {
        "image": result,
        "used": used,
        "dropped": dropped,
        "reference_id": ref_id,
        "rejected_pct": round(rejected / total * 100, 3) if total else 0.0,
        "masters": {key: True for key in masters},
        "noise_gain": round(pixel_noise(ref_crop) / max(pixel_noise(result), 1e-12), 2),
        "white_balance": ref_frame.meta.get("wb"),
    }


def pixel_noise(img: np.ndarray) -> float:
    """Ruído por pixel pela diferença entre vizinhos (MAD/√2): não confunde gradiente nem objeto com ruído."""
    lum = img.mean(axis=2) if img.ndim == 3 else img
    diff = (lum[:, 1:] - lum[:, :-1])[::2, ::2]
    return float(1.4826 * np.median(np.abs(diff - np.median(diff))) / np.sqrt(2.0))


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
