"""Planetas e superfície em vídeo ("lucky imaging"): só os quadros mais nítidos de centenas ou milhares entram.

1. achar o planeta em cada quadro (mancha brilhante), medir a nitidez e guardar o recorte; close da Lua usa o quadro todo;
2. ficar com os melhores e montar uma referência com a média dos 20 mais nítidos;
3. alinhar cada quadro à referência por correlação de fase (fração de pixel) e somar. Planeta pequeno sai ampliado 2x: os
   deslocamentos entre quadros amostram posições diferentes;
4. ruído e detalhe medidos contra o melhor quadro (quality.py), como na Lua.
A soma é feita quadro a quadro: a memória não cresce com o tamanho do vídeo.
"""
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np

from ..frames.formats import ext_of, family
from .io import Frame, UnreadableFrame, read_frame
from .stack import StackError
from .video import VideoSource, to_rgb_linear

Progress = Callable[[str, float], None]
KEEP_PCT = 30
MIN_KEEP = 5
MAX_MEASURED = 12_000       # vídeos maiores são lidos pulando quadros
MIN_CC = 0.5
UPSCALE_BELOW = 160         # diâmetro (px) abaixo do qual o resultado sai 2x maior
UPSCALE_MIN_FRAMES = 40
# Cor típica do disco (R, G, B), aproximada: câmeras planetárias gravam sem balanço de branco.
TYPICAL_COLOR = {"jupiter": (1.06, 1.0, 0.86), "saturn": (1.1, 1.0, 0.76), "mars": (1.35, 1.0, 0.66), "venus": (1.03, 1.0, 0.9),
                 "mercury": (1.04, 1.0, 0.93), "uranus": (0.8, 1.0, 1.08), "neptune": (0.72, 1.0, 1.25)}


def _blur(x: np.ndarray, s: float) -> np.ndarray:
    import cv2

    return cv2.GaussianBlur(np.ascontiguousarray(x, np.float32), (0, 0), s)


def locate(lum: np.ndarray) -> dict | None:
    """Maior mancha brilhante: centro (média pesada pela luz), diâmetro, se toca a borda e quanto do quadro ocupa."""
    import cv2

    s = _blur(lum, 1.5)
    edge = np.concatenate([s[0], s[-1], s[:, 0], s[:, -1]])
    low, top = float(np.percentile(edge, 25)), float(np.percentile(s, 99.95))
    if top - low < 0.015 or top < 1.5 * max(low, 1e-4):
        return None
    mask = (s > low + 0.22 * (top - low)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n < 2:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h, area = (int(v) for v in stats[k])
    if area < 12:
        return None
    hh, ww = lum.shape
    sub = np.where(labels[y:y + h, x:x + w] == k, s[y:y + h, x:x + w] - low, 0)
    total = float(sub.sum())
    yy, xx = np.mgrid[0:h, 0:w]
    return {"cx": x + float((sub * xx).sum()) / total, "cy": y + float((sub * yy).sum()) / total, "diameter": float(max(w, h)), "area": area,
            "touches": x <= 1 or y <= 1 or x + w >= ww - 1 or y + h >= hh - 1, "fill": area / (ww * hh), "peak": float(np.percentile(lum, 99.95))}


def detail(lum: np.ndarray, mask: np.ndarray) -> float:
    band = _blur(lum, 1.2) - _blur(lum, 3.5)
    return float(np.std(band[mask]) / max(float(np.mean(lum[mask])), 1e-6)) if mask.sum() >= 12 else 0.0


def _bright(lum: np.ndarray) -> np.ndarray:
    s = _blur(lum, 1.0)
    return s > 0.3 * float(np.percentile(s, 99.5))


def _lum(f: Frame) -> np.ndarray:
    """Luminância barata para medir (Bayer: média 2x2 sem mudar o tamanho)."""
    if f.kind == "cfa":
        import cv2

        return cv2.blur(np.ascontiguousarray(f.data), (2, 2))
    return np.ascontiguousarray(f.data.mean(axis=2) if f.data.ndim == 3 else f.data, np.float32)


def measure_video(path: str | Path) -> tuple[Frame, dict, dict]:
    """(quadro mais nítido da amostra, medidas, metadados), para o diagnóstico e a miniatura."""
    src = VideoSource(path)
    best, sizes, clipped, found, touching = None, [], [], 0, 0
    sample = np.unique(np.linspace(0, src.n - 1, min(src.n, 60)).astype(int))
    for _, f in src.frames(sample):
        lum = _lum(f)
        d = locate(lum)
        q = detail(lum, _bright(lum))
        if d:
            found += 1
            touching += d["touches"]
            sizes.append(d["diameter"])
            clipped.append(float(np.mean(lum[_bright(lum)] >= 0.985)) * 100)
        if best is None or (d is not None, q) > best[0]:
            best = ((d is not None, q), f, d)
    if best is None:
        raise UnreadableFrame("Vídeo sem quadros legíveis.")
    m = {"video": {"frames": src.n, "fps": round(src.fps, 2) if src.fps else None, "duration_s": round(src.duration_s, 1) if src.duration_s else None,
                   "found_pct": round(100 * found / len(sample)), "diameter_px": round(float(np.median(sizes)), 1) if sizes else None,
                   "clipped_pct": round(float(np.median(clipped)), 2) if clipped else 0.0,
                   "surface": bool(sizes and touching > 0.5 * found and (best[2] or {}).get("fill", 0) > 0.1)}, "disk": None}
    f = best[1]
    meta = {"width": src.width, "height": src.height, "color": f.kind, "bayer": f.pattern, "linear": f.linear}
    return f, m, meta


class _Stills:
    """Fotos avulsas com a mesma interface do vídeo."""

    def __init__(self, items: list[tuple[str, Path]]):
        self.items, self.n = items, len(items)

    def frames(self, indices=None) -> Iterator[tuple[int, Frame]]:
        for i in range(self.n) if indices is None else sorted(indices):
            yield i, read_frame(self.items[i][1])


def _phase(ref: np.ndarray, x: np.ndarray, win: np.ndarray) -> tuple[float, float]:
    import cv2

    (dx, dy), _ = cv2.phaseCorrelate(ref, x, win)
    return dx, dy


def _cc(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / max(float(np.sqrt((a * a).sum() * (b * b).sum())), 1e-9))


class _Cutter:
    """Recorta em volta do planeta (ou o quadro todo, em close) com deslocamento fracionário e ampliação."""

    def __init__(self, half_w: int, half_h: int, up: int):
        self.hw, self.hh, self.up = half_w, half_h, up
        self.size = (2 * half_w * up, 2 * half_h * up)

    def cut(self, img: np.ndarray, cx: float, cy: float, up: int | None = None) -> np.ndarray:
        import cv2

        u = up or self.up
        m = np.array([[1 / u, 0, cx - self.hw + 0.5 / u - 0.5], [0, 1 / u, cy - self.hh + 0.5 / u - 0.5]], np.float64)
        size = (2 * self.hw * u, 2 * self.hh * u)
        flags = (cv2.INTER_LANCZOS4 if u == self.up else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP
        chans = [cv2.warpAffine(np.ascontiguousarray(img[..., c]), m, size, flags=flags, borderMode=cv2.BORDER_REPLICATE) for c in range(img.shape[2])]
        return np.stack(chans, axis=2)


def stack_planetary(lights: list[tuple[str, Path]], progress: Progress, keep_pct: int = KEEP_PCT) -> dict:
    """Empilha vídeos (ou, sem vídeo, as fotos) de um planeta ou de um close da Lua."""
    from .quality import band_stats

    videos = [(fid, p) for fid, p in lights if family(ext_of(Path(p).name)) == "video"]
    dropped: list[dict] = []
    sources: list[tuple[str | None, VideoSource | _Stills]] = []
    for fid, p in videos:
        try:
            sources.append((fid, VideoSource(p)))
        except UnreadableFrame as exc:
            dropped.append({"id": fid, "reason": str(exc)})
    if sources:
        dropped += [{"id": fid, "reason": "foto avulsa: o vídeo já dá os quadros"} for fid, p in lights if (fid, p) not in videos]
        big = max(sources, key=lambda s: s[1].n)[1]
        for fid, s in [s for s in sources if (s[1].width, s[1].height) != (big.width, big.height)]:
            dropped.append({"id": fid, "reason": "tamanho diferente do vídeo principal"})
        sources = [s for s in sources if (s[1].width, s[1].height) == (big.width, big.height)]
    elif not videos and len(lights) >= 2:
        sources = [(None, _Stills(lights))]
    if not sources:
        raise StackError("Envie um vídeo do planeta (SER, AVI, MP4 ou MOV) ou pelo menos 2 fotos.")

    # 1ª passada: onde está e quão nítido é cada quadro.
    total = sum(s.n for _, s in sources)
    step = max(1, int(np.ceil(total / MAX_MEASURED)))
    rows, seen, surface_votes = [], 0, 0
    for si, (_, src) in enumerate(sources):
        for i, f in src.frames(range(0, src.n, step)):
            seen += 1
            if seen % 25 == 1:
                progress(f"Medindo a nitidez ({seen}/{total // step})", 0.02 + 0.43 * seen * step / total)
            lum = _lum(f)
            d = locate(lum)
            if d is None:
                continue
            surface_votes += d["touches"] and d["fill"] > 0.1
            y, x, r = int(d["cy"]), int(d["cx"]), int(d["diameter"] * 0.75) + 6
            roi = lum if d["touches"] else lum[max(0, y - r):y + r, max(0, x - r):x + r]
            rows.append({"s": si, "i": i, **d, "q": detail(roi, _bright(roi)), "shape": lum.shape})
    if len(rows) < 2:
        raise StackError("Não encontrei o planeta nos quadros. Confira a exposição e o foco.")
    surface = surface_votes > len(rows) / 2
    if not surface:
        diam = float(np.median([r["diameter"] for r in rows]))
        rows = [r for r in rows if not r["touches"] and abs(r["diameter"] / diam - 1) < 0.35]
        if len(rows) < 2:
            raise StackError("O planeta aparece cortado na borda em quase todos os quadros.")
    h, w = rows[0]["shape"]
    rows = [r for r in rows if r["shape"] == (h, w)]
    diam = float(np.median([r["diameter"] for r in rows]))

    chosen = []
    for si in range(len(sources)):
        group = sorted((r for r in rows if r["s"] == si), key=lambda r: -r["q"])
        chosen += group[: max(min(MIN_KEEP, len(group)), int(np.ceil(len(group) * keep_pct / 100)))]
    chosen.sort(key=lambda r: -r["q"])
    best = chosen[0]
    up = 2 if not surface and diam < UPSCALE_BELOW and len(chosen) >= UPSCALE_MIN_FRAMES else 1
    if surface:
        cutter = _Cutter(w // 2, h // 2, 1)
    else:
        half = int(np.clip(diam * 0.8 + 8, 24, 2048))
        cutter = _Cutter(half, half, up)

    import cv2

    pw, ph = 2 * cutter.hw, 2 * cutter.hh
    win = cv2.createHanningWindow((pw, ph), cv2.CV_32F)

    def center(r):
        return (cutter.hw - 0.5, cutter.hh - 0.5) if surface else (r["cx"], r["cy"])

    def plane(img, cx, cy):
        """Luminância passa-banda e normalizada do recorte, no tamanho original (para alinhar)."""
        lum = cutter.cut(img, cx, cy, 1).mean(axis=2)
        lum = np.ascontiguousarray(lum / max(float(np.percentile(lum, 99)), 1e-6), np.float32)
        return _blur(lum, 1.0) - (_blur(lum, 20.0) if surface else 0)

    def load(items) -> Iterator[tuple[dict, np.ndarray]]:
        for si, (_, src) in enumerate(sources):
            by_index = {r["i"]: r for r in items if r["s"] == si}
            for i, f in src.frames(by_index):
                yield by_index[i], to_rgb_linear(f)

    # Referência: média dos 20 melhores, alinhados ao melhor.
    progress("Montando a referência", 0.47)
    first = next(img for _, img in load([best]))
    ref = plane(first, *center(best))
    acc = np.zeros_like(ref)
    for r, img in load(chosen[:20]):
        cx, cy = center(r)
        dx, dy = _phase(ref, plane(img, cx, cy), win)
        acc += plane(img, cx + dx, cy + dy)
    ref = np.ascontiguousarray(acc / min(20, len(chosen)), np.float32)

    ch = first.shape[2]
    sums = [np.zeros((cutter.size[1], cutter.size[0], ch), np.float64) for _ in range(2)]
    counts, moved, bad, other = [0, 0], [], 0, None
    best_level = None
    limit = 0.35 * min(pw, ph)
    best_cut = None
    for k, (r, img) in enumerate(load(chosen)):
        if k % 20 == 0:
            progress(f"Alinhando e somando ({k + 1}/{len(chosen)})", 0.5 + 0.42 * k / len(chosen))
        cx, cy = center(r)
        dx, dy = _phase(ref, plane(img, cx, cy), win)
        if np.hypot(dx, dy) > limit or _cc(ref * win, plane(img, cx + dx, cy + dy) * win) < MIN_CC:
            bad += 1
            continue
        c = cutter.cut(img, cx + dx, cy + dy)
        level = max(float(np.percentile(c, 99)), 1e-6)
        best_level = best_level or level
        c *= best_level / level
        sums[k % 2] += c
        counts[k % 2] += 1
        moved.append((dx, dy))
        if r is best:
            best_cut = c
        elif other is None or r is chosen[1]:
            other = c
    n = sum(counts)
    if n < 2 or not all(counts):
        raise StackError("Os quadros não casaram entre si: vento, nuvem ou foco mudando durante o vídeo.")
    if best_cut is None:
        best_cut = other
    progress("Comparando com o melhor quadro", 0.94)
    image = np.clip(((sums[0] + sums[1]) / n), 0, None).astype(np.float32)
    h1, h2 = ((s / c).mean(axis=2).astype(np.float32) for s, c in zip(sums, counts))
    if surface:  # as bordas não têm todos os quadros: sai uma margem do tamanho do balanço
        m = int(np.ceil(np.percentile(np.abs(moved), 98))) + 1
        m = min(m, min(image.shape[:2]) // 5)
        crop = np.s_[m:image.shape[0] - m, m:image.shape[1] - m]
        image, best_cut, other, h1, h2 = image[crop], best_cut[crop], other[crop], h1[crop], h2[crop]
    lum = np.ascontiguousarray(image.mean(axis=2))
    mask = _bright(lum)
    single, second = np.ascontiguousarray(best_cut.mean(axis=2)), np.ascontiguousarray(other.mean(axis=2))
    used_ids = [fid for fid, _ in sources if fid] or [lights[r["i"]][0] for r in chosen]
    return {
        "image": image, "best_frame": np.clip(best_cut, 0, None).astype(np.float32), "used": used_ids, "dropped": dropped, "not_sharp": [],
        "reference_id": sources[best["s"]][0] or lights[best["i"]][0], "rejected_pct": 0.0, "masters": {}, "drizzle": None, "nights": 1,
        "cosmetic_fixed": None, "debayer": "bilinear", "white_balance": None,
        "frame_stats": band_stats(single, single, second, mask, 2.0), "stack_stats": band_stats(lum, h1, h2, mask, 4.0),
        "planetary": {"frames_total": total, "frames_measured": seen, "frames_used": n, "frames_bad": bad, "keep_pct": keep_pct, "surface": surface,
                      "diameter_px": round(diam * up, 1), "upscale": up},
    }


# ------------------------------------------------------------------ tratamento

def align_channels(img: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """Dispersão da atmosfera: perto do horizonte, o azul e o vermelho saem deslocados. Junta R e B ao verde."""
    import cv2

    if img.shape[2] != 3:
        return img, []
    h, w = img.shape[:2]
    win = cv2.createHanningWindow((w, h), cv2.CV_32F)
    out, shifts = img.copy(), []
    norm = [_blur(img[..., c] / max(float(np.percentile(img[..., c], 99.5)), 1e-6), 1.5) for c in range(3)]
    for c in (0, 2):
        dx, dy = _phase(norm[1], norm[c], win)
        size = float(np.hypot(dx, dy))
        shifts.append(round(size, 2))
        if 0.1 < size < 0.08 * min(h, w):
            out[..., c] = cv2.warpAffine(np.ascontiguousarray(img[..., c]), np.array([[1, 0, dx], [0, 1, dy]], np.float64), (w, h),
                                         flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    return np.clip(out, 0, None), shifts


def region(img: np.ndarray, target: str | None) -> dict:
    """Área do planeta para `lunar.treat`: onde medir brilho, nitidez e cor."""
    lum = np.ascontiguousarray(img.mean(axis=2))
    d = locate(lum)
    if d is None:
        raise StackError("Não encontrei o planeta nesta imagem.")
    return {"disk": {"cx": d["cx"], "cy": d["cy"], "r": 0.62 * d["diameter"]}, "mask": _bright(lum), "color": TYPICAL_COLOR.get(target or "")}
