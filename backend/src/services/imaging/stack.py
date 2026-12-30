"""Empilhamento (fila heavy): masters de calibração, calibração, debayer, alinhamento e integração com rejeição.

Ordem, como nos programas clássicos (DSS, Siril):
1. masters por mediana: bias, dark, flat-dark e flat (o flat menos o flat-dark ou o bias, normalizado por canal do
   Bayer). Em várias noites (sessões juntas), cada noite usa os próprios masters;
2. cada light: (light - dark ou bias) / flat, ainda no mosaico Bayer; correção cosmética (pixel quente isolado vira a
   média dos vizinhos da mesma cor); depois debayer: Malvar-He-Cutler (padrão) ou bilinear;
3. alinhamento por triângulos de estrelas (astroalign) com o melhor frame como referência; transformação de
   similaridade (translação, rotação e escala) aplicada com OpenCV;
4. integração: os frames alinhados (fundo igualado ao da referência) vão para um arquivo em disco (float16) e são
   integrados por blocos de linhas, então cabe em memória com qualquer número de frames. Com 5 ou mais frames, cada
   pixel fora de [mediana - k·σ, mediana + k·σ] (σ pelo MAD) é ignorado: tira satélite, avião e pixel quente sem que o
   próprio outlier "puxe" o centro ou infle o desvio, o que acontece com média e desvio padrão em poucos frames;
5. corte das bordas que nem todos os frames cobrem;
6. drizzle 2x (opcional): cada pixel calibrado de cada frame (no Bayer, só no canal da própria cor: "Bayer drizzle")
   é "pingado" numa grade 2x mais fina como uma gota quadrada de lado pixfrac, com peso pela área de sobreposição.
   Os pixels rejeitados na integração normal ficam de fora; buraco sem gota recebe a integração normal ampliada.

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
class CalibrationSet:
    darks: list[Path] = field(default_factory=list)
    flats: list[Path] = field(default_factory=list)
    bias: list[Path] = field(default_factory=list)
    flat_darks: list[Path] = field(default_factory=list)


@dataclass
class StackInputs:
    lights: list[tuple[str, Path]]           # (id, caminho), o primeiro é a referência
    darks: list[Path] = field(default_factory=list)
    flats: list[Path] = field(default_factory=list)
    bias: list[Path] = field(default_factory=list)
    flat_darks: list[Path] = field(default_factory=list)
    sigma_low: float = 3.0
    sigma_high: float = 3.0
    rejection: bool = True
    debayer: str = "mhc"                      # "mhc" (Malvar-He-Cutler) ou "bilinear"
    cosmetic: bool = True
    drizzle: int = 1                          # 1 ou 2
    pixfrac: float = 0.7
    extra_sets: list[CalibrationSet] = field(default_factory=list)   # calibração das outras noites (grupo 1, 2...)
    light_group: dict[str, int] = field(default_factory=dict)        # id do light -> grupo (0 = esta sessão)

    def calibration(self, group: int) -> CalibrationSet:
        if group == 0:
            return CalibrationSet(self.darks, self.flats, self.bias, self.flat_darks)
        return self.extra_sets[group - 1]


# ------------------------------------------------------------------ debayer

_K_RB = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=np.float32) / 4.0
_K_G = np.array([[0, 1, 0], [1, 4, 1], [0, 1, 0]], dtype=np.float32) / 4.0


def cfa_masks(shape: tuple[int, int], pattern: str) -> dict[str, np.ndarray]:
    h, w = shape
    masks = {c: np.zeros((h, w), dtype=np.float32) for c in "RGB"}
    for (r, c), color in zip([(0, 0), (0, 1), (1, 0), (1, 1)], pattern):
        masks[color][r::2, c::2] = 1.0
    return masks


# Malvar, He & Cutler (2004): interpolação linear com correção pelo gradiente do canal medido no ponto. Exata em
# cor uniforme e com bem menos cor falsa e serrilhado que a bilinear (~5 dB de PSNR em fotos de teste).
_MHC_G = np.array([[0, 0, -1, 0, 0], [0, 0, 2, 0, 0], [-1, 2, 4, 2, -1], [0, 0, 2, 0, 0], [0, 0, -1, 0, 0]], np.float32) / 8
_MHC_ROW = np.array([[0, 0, 0.5, 0, 0], [0, -1, 0, -1, 0], [-1, 4, 5, 4, -1], [0, -1, 0, -1, 0], [0, 0, 0.5, 0, 0]], np.float32) / 8
_MHC_COL = _MHC_ROW.T.copy()
_MHC_DIAG = np.array([[0, 0, -1.5, 0, 0], [0, 2, 0, 2, 0], [-1.5, 0, 6, 0, -1.5], [0, 2, 0, 2, 0], [0, 0, -1.5, 0, 0]], np.float32) / 8


def _debayer_mhc(cfa: np.ndarray, pattern: str) -> np.ndarray:
    import cv2

    h, w = cfa.shape
    pos = {color: [] for color in "RGB"}
    for (r, c), color in zip([(0, 0), (0, 1), (1, 0), (1, 1)], pattern):
        pos[color].append((r, c))
    (rr, rc), (br, bc) = pos["R"][0], pos["B"][0]
    conv = {name: cv2.filter2D(cfa, -1, k, borderType=cv2.BORDER_REFLECT_101)
            for name, k in (("g", _MHC_G), ("row", _MHC_ROW), ("col", _MHC_COL), ("diag", _MHC_DIAG))}
    out = np.empty((h, w, 3), np.float32)
    out[..., 1] = conv["g"]
    for r, c in pos["G"]:
        out[r::2, c::2, 1] = cfa[r::2, c::2]
        g_in_r_row = r == rr
        # No verde da linha do vermelho, o vermelho está na horizontal ("row") e o azul na vertical ("col").
        out[r::2, c::2, 0] = conv["row" if g_in_r_row else "col"][r::2, c::2]
        out[r::2, c::2, 2] = conv["col" if g_in_r_row else "row"][r::2, c::2]
    out[rr::2, rc::2, 0] = cfa[rr::2, rc::2]
    out[rr::2, rc::2, 2] = conv["diag"][rr::2, rc::2]
    out[br::2, bc::2, 2] = cfa[br::2, bc::2]
    out[br::2, bc::2, 0] = conv["diag"][br::2, bc::2]
    return np.clip(out, 0, None)


def debayer(cfa: np.ndarray, pattern: str, method: str = "bilinear") -> np.ndarray:
    """"mhc": Malvar-He-Cutler (padrão). "bilinear": convolução, exata nas posições medidas e média dos vizinhos."""
    import cv2

    if method == "mhc":
        return _debayer_mhc(np.ascontiguousarray(cfa, dtype=np.float32), pattern)
    masks = cfa_masks(cfa.shape, pattern)
    out = np.empty((*cfa.shape, 3), dtype=np.float32)
    for i, color in enumerate("RGB"):
        k = _K_G if color == "G" else _K_RB
        out[..., i] = cv2.filter2D(cfa * masks[color], -1, k, borderType=cv2.BORDER_REFLECT_101)
    return out


def to_rgb(frame: Frame, method: str = "bilinear") -> np.ndarray:
    """(H, W, C): C = 3 (cor) ou 1 (mono)."""
    if frame.kind == "cfa":
        return debayer(frame.data, frame.pattern, method)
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


LABELS = {"bias": "bias", "dark": "darks", "flat": "flats", "flat_dark": "flat-darks"}


def cosmetic(frame: Frame, k: float = 8.0, ratio: float = 0.15) -> tuple[Frame, int]:
    """Pixel quente isolado: muito acima do fundo local E nenhum vizinho (de qualquer cor) acompanha. Estrela, mesmo
    pequena, acende os vizinhos; pixel quente não. Troca pela média dos vizinhos da mesma cor (distância 2 no Bayer)."""
    import cv2

    d = frame.data
    planes = [d] if d.ndim == 2 else [d[..., i] for i in range(d.shape[2])]
    step = 2 if frame.kind == "cfa" else 1
    fixed = 0
    out_planes = []
    for p in planes:
        p = np.ascontiguousarray(p, dtype=np.float32)
        bg = cv2.medianBlur(p, 5)
        resid = p - bg
        sigma = 1.4826 * float(np.median(np.abs(resid[::4, ::4]))) or 1e-6
        ring = np.ones((3, 3), np.uint8)
        ring[1, 1] = 0
        nmax = cv2.dilate(p, ring)
        hot = (resid > k * sigma) & ((nmax - bg) < ratio * resid)
        ys, xs = np.nonzero(hot)
        if len(ys):
            h, w = p.shape
            acc = np.zeros(len(ys), np.float32)
            cnt = np.zeros(len(ys), np.float32)
            for dy, dx in ((-step, 0), (step, 0), (0, -step), (0, step)):
                yy, xx = ys + dy, xs + dx
                ok = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w)
                acc[ok] += p[yy[ok], xx[ok]]
                cnt[ok] += 1
            p = p.copy()
            p[ys, xs] = acc / np.maximum(cnt, 1)
            fixed += len(ys)
        out_planes.append(p)
    data = out_planes[0] if d.ndim == 2 else np.stack(out_planes, axis=2)
    return Frame(data, frame.kind, frame.pattern, frame.linear, frame.meta), fixed


def build_masters(inp: StackInputs | CalibrationSet, work: Path) -> dict:
    masters: dict = {}
    work.mkdir(parents=True, exist_ok=True)
    if inp.bias:
        masters["bias"], _ = _median_combine(inp.bias, work, "bias")
    if inp.darks:
        masters["dark"], _ = _median_combine(inp.darks, work, "dark")
    if getattr(inp, "flat_darks", None):
        masters["flat_dark"], _ = _median_combine(inp.flat_darks, work, "flat_dark")
    if inp.flats:
        offset = masters.get("flat_dark", masters.get("bias"))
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
    if inp.drizzle not in (1, 2):
        raise StackError("Drizzle só em 1x ou 2x.")
    groups = sorted({inp.light_group.get(fid, 0) for fid, _ in inp.lights})
    progress("Montando os masters de calibração", 0.02)
    masters_by_group = {g: build_masters(inp.calibration(g), work / f"g{g}") for g in groups}
    cosmetic_fixed = 0

    def calibrated(fid: str, path: Path) -> Frame:
        nonlocal cosmetic_fixed
        f = calibrate(read_frame(path), masters_by_group[inp.light_group.get(fid, 0)])
        if inp.cosmetic:
            f, n_fixed = cosmetic(f)
            cosmetic_fixed += n_fixed
        return f

    def as_rgb(f: Frame) -> np.ndarray:
        rgb = to_rgb(f, inp.debayer)
        wb = f.meta.get("wb")
        if wb and f.kind == "cfa":
            rgb *= np.asarray(wb, dtype=np.float32)
        return rgb

    ref_id, ref_path = inp.lights[0]
    ref_frame = calibrated(ref_id, ref_path)
    ref_rgb = as_rgb(ref_frame)
    ref_pts = star_points(ref_rgb)
    if len(ref_pts) < 3:
        raise StackError("A referência (melhor frame) não tem estrelas suficientes para alinhar.")
    shape = ref_rgb.shape
    ref_valid = np.ones(shape[:2], bool)
    ref_med = _channel_medians(ref_rgb, ref_valid)

    n = len(inp.lights)
    drizzle = inp.drizzle == 2
    frame_bytes = int(np.prod(shape)) * 2
    need = frame_bytes * n * (2 if drizzle else 1) + 512 * 1024 * 1024
    free = shutil.disk_usage(work).free
    if free < need:
        raise StackError(f"Pouco espaço em disco para empilhar {n} frames (precisa de ~{need / 1e9:.1f} GB livres no volume, há {free / 1e9:.1f} GB).")
    # Frames alinhados num arquivo em disco (float16: ~0,05% de precisão relativa, bem abaixo do ruído de um frame).
    # Fora da área coberta pelo frame: NaN, que a integração ignora.
    cube = np.lib.format.open_memmap(work / "aligned.npy", mode="w+", dtype=np.float16, shape=(n, *shape))
    raw_cube = None
    if drizzle:  # frames calibrados (ainda no Bayer) para a segunda passada
        raw_cube = np.lib.format.open_memmap(work / "calibrated.npy", mode="w+", dtype=np.float16, shape=(n, *ref_frame.data.shape))
    used: list[str] = []
    dropped: list[dict] = []
    matrices: list[np.ndarray] = []
    offsets: list[np.ndarray] = []
    wb_used = ref_frame.meta.get("wb")

    for i, (fid, path) in enumerate(inp.lights):
        progress(f"Alinhando ({i + 1}/{n})", 0.1 + (0.45 if drizzle else 0.55) * i / n)
        if i == 0:
            frame, img, valid, matrix = ref_frame, ref_rgb, ref_valid, np.array([[1.0, 0, 0], [0, 1.0, 0]])
        else:
            try:
                frame = calibrated(fid, path)
                rgb = as_rgb(frame)
                if rgb.shape != shape:
                    raise StackError("tamanho diferente da referência")
                matrix = find_transform(star_points(rgb), ref_pts)
                img, valid = warp(rgb, matrix)
            except StackError as exc:
                dropped.append({"id": fid, "reason": str(exc)})
                continue
        offset = ref_med - _channel_medians(img, valid)
        img = img + offset  # fundo igualado ao da referência
        img[~valid] = np.nan
        k_i = len(used)
        cube[k_i] = img.astype(np.float16)
        if raw_cube is not None:
            raw_cube[k_i] = frame.data.astype(np.float16)
        used.append(fid)
        matrices.append(matrix)
        offsets.append(offset)

    if len(used) < 2:
        raise StackError("Menos de 2 frames puderam ser alinhados: confira se são do mesmo alvo e têm estrelas nítidas.")
    k = len(used)
    reject = inp.rejection and k >= MIN_REJECTION_FRAMES
    rej_mask = np.lib.format.open_memmap(work / "rejected.npy", mode="w+", dtype=np.bool_, shape=(k, *shape[:2])) if drizzle else None
    result = np.empty(shape, dtype=np.float32)
    count = np.empty(shape[:2], dtype=np.uint16)
    rejected = 0
    total = 0
    row_bytes = k * int(np.prod(shape[1:])) * 4
    rows_per_chunk = max(1, int(256 * 1024 * 1024 // max(row_bytes, 1)))
    span = 0.2 if drizzle else 0.3
    base = 0.55 if drizzle else 0.65
    for r0 in range(0, shape[0], rows_per_chunk):
        progress("Integrando com rejeição" if reject else "Integrando", base + span * r0 / shape[0])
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
            if rej_mask is not None:
                rej_mask[:, r0:r0 + rows_per_chunk] = (finite & ~keep).any(axis=-1)
            block = np.where(keep, block, np.nan)
        with np.errstate(all="ignore"):
            out = np.nanmean(block, axis=0)
        result[r0:r0 + rows_per_chunk] = np.nan_to_num(out, nan=0.0)
        del block, finite
    del cube
    (work / "aligned.npy").unlink(missing_ok=True)

    progress("Cortando as bordas", 0.8 if drizzle else 0.96)
    coverage = count >= max(1, int(0.9 * k))
    rows = np.where(coverage.mean(axis=1) > 0.99)[0]
    cols = np.where(coverage.mean(axis=0) > 0.99)[0]
    box = (rows[0], rows[-1] + 1, cols[0], cols[-1] + 1) if len(rows) > 10 and len(cols) > 10 else (0, shape[0], 0, shape[1])
    ref_crop = ref_rgb[box[0]:box[1], box[2]:box[3]]
    normal = np.ascontiguousarray(np.clip(result[box[0]:box[1], box[2]:box[3]], 0.0, None), dtype=np.float32)
    noise_gain = round(pixel_noise(ref_crop) / max(pixel_noise(normal), 1e-12), 2)

    final = normal
    drizzle_info = None
    if drizzle:
        progress("Drizzle 2x", 0.82)
        driz, holes = drizzle_integrate(raw_cube, ref_frame, matrices, offsets, rej_mask, result, inp.pixfrac,
                                        lambda f: progress("Drizzle 2x", 0.82 + 0.15 * f), wb_used)
        del raw_cube, rej_mask
        final = np.ascontiguousarray(np.clip(driz[2 * box[0]:2 * box[1], 2 * box[2]:2 * box[3]], 0.0, None), dtype=np.float32)
        drizzle_info = {"scale": 2, "pixfrac": inp.pixfrac, "holes_pct": round(holes * 100, 3)}
    for name in ("calibrated.npy", "rejected.npy"):
        (work / name).unlink(missing_ok=True)

    return {
        "image": final,
        "best_frame": np.ascontiguousarray(np.clip(ref_crop, 0.0, None), dtype=np.float32),
        "used": used,
        "dropped": dropped,
        "reference_id": ref_id,
        "rejected_pct": round(rejected / total * 100, 3) if total else 0.0,
        "masters": {key: True for m in masters_by_group.values() for key in m},
        "noise_gain": noise_gain,
        "white_balance": ref_frame.meta.get("wb"),
        "debayer": inp.debayer if ref_frame.kind == "cfa" else None,
        "cosmetic_fixed": cosmetic_fixed if inp.cosmetic else None,
        "drizzle": drizzle_info,
        "nights": len(groups),
    }


def single_frame(inp: StackInputs) -> tuple[str, np.ndarray]:
    """O melhor light sozinho, calibrado: usado quando não dá para empilhar."""
    fid, path = inp.lights[0]
    f = read_frame(path)
    if inp.cosmetic:
        f, _ = cosmetic(f)
    rgb = to_rgb(f, inp.debayer)
    wb = f.meta.get("wb")
    if wb and f.kind == "cfa":
        rgb = rgb * np.asarray(wb, dtype=np.float32)
    return fid, np.ascontiguousarray(np.clip(rgb, 0.0, None), dtype=np.float32)


def drizzle_integrate(raw_cube, ref_frame: Frame, matrices: list[np.ndarray], offsets: list[np.ndarray], rej_mask,
                      fallback: np.ndarray, pixfrac: float, progress: Callable[[float], None], wb=None, scale: int = 2) -> tuple[np.ndarray, float]:
    """Drizzle (Fruchter & Hook 2002) com gota quadrada alinhada aos eixos e peso pela área de sobreposição.

    No Bayer, cada pixel só alimenta o próprio canal. Canal por canal para caber na memória (acumulador e peso de um
    canal na grade 2x). Devolve a imagem 2x e a fração de pixels sem nenhuma gota (preenchidos com `fallback` ampliado).
    """
    import cv2

    h, w = raw_cube.shape[1:3]
    n_ch = fallback.shape[2]
    H, W = h * scale, w * scale
    drop = pixfrac * scale  # lado da gota em pixels de saída
    out = np.empty((H, W, n_ch), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    xx = xx.astype(np.float32).ravel()
    yy = yy.astype(np.float32).ravel()
    cfa = ref_frame.kind == "cfa"
    masks = cfa_masks((h, w), ref_frame.pattern) if cfa else None
    holes_total = 0
    for ch in range(n_ch):
        acc = np.zeros(H * W, np.float32)
        wsum = np.zeros(H * W, np.float32)
        if cfa:
            sel = masks["RGB"[ch]].ravel() > 0
        else:
            sel = np.ones(h * w, bool)
        sx, sy = xx[sel], yy[sel]
        for i, m in enumerate(matrices):
            progress((ch * len(matrices) + i) / (n_ch * len(matrices)))
            data = np.asarray(raw_cube[i], dtype=np.float32)
            plane = data if data.ndim == 2 else data[..., ch]
            vals = plane.ravel()[sel]
            if cfa and wb:
                vals = vals * float(wb[ch])
            vals = vals + float(offsets[i][ch])
            # Posição alinhada (na grade da referência) e rejeição da integração normal nesse ponto.
            ax = m[0, 0] * sx + m[0, 1] * sy + m[0, 2]
            ay = m[1, 0] * sx + m[1, 1] * sy + m[1, 2]
            ix, iy = np.rint(ax).astype(np.int64), np.rint(ay).astype(np.int64)
            ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h) & np.isfinite(vals)
            if rej_mask is not None:
                ok[ok] &= ~np.asarray(rej_mask[i])[iy[ok], ix[ok]]
            X = (ax[ok] + 0.5) * scale - 0.5
            Y = (ay[ok] + 0.5) * scale - 0.5
            v = vals[ok]
            cx, cy = np.rint(X).astype(np.int64), np.rint(Y).astype(np.int64)
            for oy in (-1, 0, 1):
                py = cy + oy
                over_y = np.clip(np.minimum(Y + drop / 2, py + 0.5) - np.maximum(Y - drop / 2, py - 0.5), 0, None)
                for ox in (-1, 0, 1):
                    px = cx + ox
                    over_x = np.clip(np.minimum(X + drop / 2, px + 0.5) - np.maximum(X - drop / 2, px - 0.5), 0, None)
                    wgt = over_x * over_y
                    good = (wgt > 0) & (px >= 0) & (px < W) & (py >= 0) & (py < H)
                    idx = py[good] * W + px[good]
                    np.add.at(acc, idx, (v[good] * wgt[good]).astype(np.float32))
                    np.add.at(wsum, idx, wgt[good].astype(np.float32))
        up = cv2.resize(fallback[..., ch], (W, H), interpolation=cv2.INTER_CUBIC).ravel()
        has = wsum > 1e-6
        holes_total += int((~has).sum())
        plane_out = np.where(has, acc / np.maximum(wsum, 1e-12), up)
        out[..., ch] = plane_out.reshape(H, W).astype(np.float32)
        del acc, wsum
    return out, holes_total / (H * W * n_ch)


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
