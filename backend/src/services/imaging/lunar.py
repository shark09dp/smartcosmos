"""Lua (e discos grandes): detecção do disco, nitidez, empilhamento por superfície e tratamento próprio.

O caminho de céu profundo não serve aqui: não há estrelas para alinhar, o fundo é preto de verdade e o sinal é forte.
1. disco: círculo ajustado ao limbo (RANSAC no contorno), que também funciona com a Lua em fase ou cortada na borda;
2. nitidez: energia do detalhe médio (1,5 a 4 px) na parte iluminada. Só compara frames da MESMA exposição, porque a
   curva do JPG muda o contraste;
3. alinhamento: centro do disco, correlação de fase, ECC (translação e rotação) e uma malha de deslocamentos locais, que
   desfaz a turbulência do ar;
4. integração: média com rejeição por mediana e MAD, dos frames mais nítidos;
5. ruído e detalhe medidos entre frames e entre metades do empilhamento (ver quality.py): sem confundir ruído com nitidez.

Imagens em RGB linear. JPG e TIFF comuns têm a curva sRGB desfeita na leitura (aproximação: a câmera aplica a própria).
"""
import shutil
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .io import Frame, read_frame
from .stack import StackError, build_masters, calibrate, to_rgb

Progress = Callable[[str, float], None]
DETECT_SIDE = 1000
MIN_RADIUS_FRAC = 0.03      # raio mínimo do disco (fração do menor lado) para o método lunar
MARGIN = 1.12               # recorte: raio x margem
CUT_PCT = 1.5               # % do disco fora do quadro a partir da qual a Lua conta como cortada
KEEP_PCT = 60               # % dos frames mais nítidos que entram
MIN_KEEP = 5
MIN_CC = 0.6                # correlação mínima com a referência


def to_linear(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, ((np.clip(x, 0, None) + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.clip(x, 1e-9, None) ** (1 / 2.4) - 0.055).astype(np.float32)


def _blur(x: np.ndarray, s: float) -> np.ndarray:
    import cv2

    return cv2.GaussianBlur(x, (0, 0), s)


# ------------------------------------------------------------------ disco

def _fit_circle(p: np.ndarray, rng: np.random.Generator, max_r: float) -> tuple[float, float, float, np.ndarray] | None:
    """Círculo com mais pontos do contorno por perto (RANSAC) e refino por mínimos quadrados."""
    n = len(p)
    if n < 20:
        return None
    tri = p[rng.integers(0, n, (400, 3))]
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    d = 2 * (a[:, 0] * (b[:, 1] - c[:, 1]) + b[:, 0] * (c[:, 1] - a[:, 1]) + c[:, 0] * (a[:, 1] - b[:, 1]))
    ok = np.abs(d) > 1e-3
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    a2, b2, c2 = (a ** 2).sum(1), (b ** 2).sum(1), (c ** 2).sum(1)
    ux = (a2 * (b[:, 1] - c[:, 1]) + b2 * (c[:, 1] - a[:, 1]) + c2 * (a[:, 1] - b[:, 1])) / d
    uy = (a2 * (c[:, 0] - b[:, 0]) + b2 * (a[:, 0] - c[:, 0]) + c2 * (b[:, 0] - a[:, 0])) / d
    r = np.hypot(a[:, 0] - ux, a[:, 1] - uy)
    good = (r > 4) & (r < max_r)
    if not good.any():
        return None
    ux, uy, r = ux[good], uy[good], r[good]
    s = p[:: max(1, n // 400)]
    dist = np.abs(np.hypot(s[:, 0] - ux[:, None], s[:, 1] - uy[:, None]) - r[:, None])
    tol = np.maximum(1.0, 0.012 * r)
    best = int(np.argmax((dist < tol[:, None]).sum(1)))
    cx, cy, rad = float(ux[best]), float(uy[best]), float(r[best])
    for _ in range(4):
        near = np.abs(np.hypot(p[:, 0] - cx, p[:, 1] - cy) - rad) < max(1.0, 0.012 * rad)
        if near.sum() < 10:
            return None
        q = p[near]
        sol, *_ = np.linalg.lstsq(np.column_stack([2 * q, np.ones(len(q))]), (q ** 2).sum(1), rcond=None)
        cx, cy = float(sol[0]), float(sol[1])
        rad = float(np.sqrt(max(sol[2] + cx * cx + cy * cy, 1.0)))
    near = np.abs(np.hypot(p[:, 0] - cx, p[:, 1] - cy) - rad) < max(1.5, 0.015 * rad)
    return cx, cy, rad, near


def find_disk(lum: np.ndarray) -> dict | None:
    """Disco brilhante de borda nítida (Lua). `lum` em qualquer curva. Devolve centro, raio e % fora do quadro, em px."""
    import cv2

    h, w = lum.shape
    f = min(1.0, DETECT_SIDE / max(h, w))
    s = cv2.resize(np.ascontiguousarray(lum, np.float32), None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else np.ascontiguousarray(lum, np.float32)
    s = _blur(s, 1.5)
    hs, ws = s.shape
    top, low = float(np.percentile(s, 99.7)), float(np.percentile(s, 2))
    if top - low < 0.01 or top < 4 * max(low, 1e-4):
        return None
    mask = (s > low + 0.25 * (top - low)).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(contour))
    if area < 60:
        return None
    pts = contour[:, 0].astype(np.float64)
    inside = (pts[:, 0] > 2) & (pts[:, 1] > 2) & (pts[:, 0] < ws - 3) & (pts[:, 1] < hs - 3)
    pts = pts[inside]
    fit = _fit_circle(pts, np.random.default_rng(7), 1.5 * max(hs, ws))
    if fit is None:
        return None
    cx, cy, r, near = fit
    if r < MIN_RADIUS_FRAC * min(hs, ws):  # estrela inchada ou planeta: sem superfície para alinhar
        return None
    # O limbo cobre um bom arco do círculo, e o brilho despenca ao cruzá-lo (nebulosa e galáxia caem devagar).
    ang = np.arctan2(pts[near, 1] - cy, pts[near, 0] - cx)
    arc = len(np.unique(((ang + np.pi) / (2 * np.pi) * 72).astype(int) % 72)) / 72
    if arc < 0.28:
        return None
    step = max(2.5, 0.05 * r)

    def ring(rad: float) -> float:
        x, y = np.rint(cx + rad * np.cos(ang)).astype(int), np.rint(cy + rad * np.sin(ang)).astype(int)
        ok = (x >= 0) & (y >= 0) & (x < ws) & (y < hs)
        return float(np.median(s[y[ok], x[ok]])) if ok.sum() > 5 else np.nan

    inner, outer = ring(r - step), ring(r + step)
    if not np.isfinite(inner) or (np.isfinite(outer) and outer - low > 0.35 * (inner - low)):
        return None
    yy, xx = np.mgrid[0:hs, 0:ws]
    seen = float((np.hypot(xx - cx, yy - cy) <= r).sum()) / (np.pi * r * r)
    lit = area / max(np.pi * r * r * min(seen, 1.0), 1.0)
    return {"cx": (cx + 0.5) / f - 0.5, "cy": (cy + 0.5) / f - 0.5, "r": r / f, "cut_pct": round(max(0.0, 1 - seen) * 100, 2),
            "lit_pct": round(min(lit, 1.0) * 100, 1), "radius_frac": round(r / min(hs, ws), 4)}


def lit_mask(lum: np.ndarray, cx: float, cy: float, r: float, inner: float = 0.88) -> np.ndarray:
    """Parte iluminada, longe do limbo e do terminador (onde o contraste é da borda, não do detalhe)."""
    h, w = lum.shape
    yy, xx = np.ogrid[0:h, 0:w]
    disk = (xx - cx) ** 2 + (yy - cy) ** 2 < (inner * r) ** 2
    if not disk.any():
        return disk
    sm = _blur(np.ascontiguousarray(np.nan_to_num(lum), np.float32), max(1.0, r / 60))
    return disk & (sm > 0.3 * float(np.percentile(sm[disk], 95)))


def sharpness(lum: np.ndarray, mask: np.ndarray) -> float:
    if mask.sum() < 50:
        return 0.0
    band = _blur(lum, 1.5) - _blur(lum, 4.0)
    return float(np.std(band[mask]) / max(float(np.mean(lum[mask])), 1e-6))


def measure_disk(frame: Frame) -> dict | None:
    """Medidas do disco para o diagnóstico (px do sensor)."""
    from .io import luminance

    lum, scale = luminance(frame)
    d = find_disk(lum)
    if d is None:
        return None
    r = int(d["r"] * 1.05) + 8
    y0, x0 = max(0, int(d["cy"]) - r), max(0, int(d["cx"]) - r)
    sub = np.ascontiguousarray(lum[y0:int(d["cy"]) + r, x0:int(d["cx"]) + r])
    if sub.size == 0:
        return None
    level = float(np.percentile(sub, 99.5))
    lin = sub if frame.linear else to_linear(sub)
    m = lit_mask(lin, d["cx"] - x0, d["cy"] - y0, d["r"])
    return {"radius_px": round(d["r"] * scale, 1), "radius_frac": d["radius_frac"], "cut_pct": d["cut_pct"], "lit_pct": d["lit_pct"],
            "sharpness": round(sharpness(lin, m), 5), "level": round(level, 4),
            "clipped_pct": round(float(np.mean(sub[m] >= 0.98)) * 100, 3) if m.any() else 0.0}


# ------------------------------------------------------------------ empilhamento

def _read_linear(path: Path, masters: dict, debayer: str, calibrated: set | None = None) -> np.ndarray:
    f = read_frame(path)
    if f.linear and masters:  # JPG já vem processado pela câmera: dark e flat não se aplicam
        f = calibrate(f, masters)
        if calibrated is not None:
            calibrated.add(path)
    rgb = to_rgb(f, debayer)
    wb = f.meta.get("wb")
    if wb and f.kind == "cfa":
        rgb = rgb * np.asarray(wb, np.float32)
    return np.ascontiguousarray(rgb if f.linear else to_linear(rgb), np.float32)


def _stack3(x: np.ndarray, like: int) -> np.ndarray:
    return x[..., None] if like == 1 and x.ndim == 2 else x


def _high_pass(lum: np.ndarray, level: float) -> np.ndarray:
    g = lum / max(level, 1e-6)
    return np.ascontiguousarray(_blur(g, 2.0) - _blur(g, 25.0), np.float32)


class Aligner:
    """Alinha recortes ao recorte de referência: devolve o frame reamostrado UMA vez (sem perder nitidez duas vezes)."""

    def __init__(self, ref: np.ndarray, half: int, radius: float, mask: np.ndarray, level: float):
        self.half, self.radius, self.n = half, radius, 2 * half
        self.xx, self.yy = np.meshgrid(np.arange(self.n, dtype=np.float32), np.arange(self.n, dtype=np.float32))
        rr = np.hypot(self.xx - half, self.yy - half)
        self.window = np.clip((radius * 0.97 - rr) / max(radius * 0.05, 2.0), 0, 1).astype(np.float32)
        self.mask = mask
        self.ref_hp = _high_pass(ref.mean(axis=2), level)
        self.f = min(1.0, 1400 / self.n)

    def _small(self, x: np.ndarray) -> np.ndarray:
        import cv2

        return cv2.resize(x * self.window, None, fx=self.f, fy=self.f, interpolation=cv2.INTER_AREA)

    def align(self, img: np.ndarray, disk: dict) -> tuple[np.ndarray, np.ndarray, dict]:
        """(imagem alinhada, máscara válida, {cc, rotation_deg, seeing_px})."""
        import cv2

        n, half, f = self.n, self.half, self.f
        shift = np.array([[1, 0, disk["cx"] - half], [0, 1, disk["cy"] - half], [0, 0, 1]], np.float64)
        inv = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        lum = np.ascontiguousarray(img.mean(axis=2), np.float32)
        crop = cv2.warpAffine(lum, shift[:2], (n, n), flags=inv)
        level = float(np.median(crop[self.mask])) if self.mask.any() else 1.0
        hp = _high_pass(crop, level)
        (dx, dy), _ = cv2.phaseCorrelate(self.ref_hp * self.window, hp * self.window)
        if np.hypot(dx, dy) > 0.2 * self.radius:
            dx = dy = 0.0
        w0 = np.array([[1, 0, dx * f], [0, 1, dy * f]], np.float32)
        try:
            cc, warp = cv2.findTransformECC(self._small(self.ref_hp), self._small(hp), w0, cv2.MOTION_EUCLIDEAN,
                                            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-5), None, 3)
        except cv2.error as exc:
            raise StackError("a superfície da Lua não casou com a referência") from exc
        if cc < MIN_CC:
            raise StackError(f"a superfície da Lua não casou com a referência (correlação {cc:.2f})")
        m = np.vstack([warp.astype(np.float64), [0, 0, 1]])
        m[:2, 2] = m[:2, 2] / f  # escala do ECC -> pixels do recorte
        full = shift @ m
        flow, seeing = self._local(hp, m)
        ux, uy = self.xx + flow[..., 0], self.yy + flow[..., 1]
        mx = (full[0, 0] * ux + full[0, 1] * uy + full[0, 2]).astype(np.float32)
        my = (full[1, 0] * ux + full[1, 1] * uy + full[1, 2]).astype(np.float32)
        out = np.stack([cv2.remap(img[..., c], mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE) for c in range(img.shape[2])], axis=2)
        h, w = img.shape[:2]
        valid = (mx >= 1) & (my >= 1) & (mx <= w - 2) & (my <= h - 2)
        return out, valid, {"cc": round(float(cc), 3), "rotation_deg": round(float(np.degrees(np.arctan2(m[1, 0], m[0, 0]))), 3),
                            "seeing_px": round(seeing, 2)}

    def _local(self, hp: np.ndarray, m: np.ndarray) -> tuple[np.ndarray, float]:
        """Malha de deslocamentos locais por correlação de fase, suavizada e pesada pela resposta."""
        import cv2

        n = self.n
        size = int(np.clip(self.radius / 5.5, 48, 256)) // 2 * 2
        step = max(16, int(size * 0.62))
        zero = np.zeros((n, n, 2), np.float32)
        cs = np.arange(size // 2, n - size // 2 + 1, step)
        if len(cs) < 3:
            return zero, 0.0
        warped = cv2.warpAffine(hp, m[:2], (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        hann = cv2.createHanningWindow((size, size), cv2.CV_32F)
        d = np.zeros((len(cs), len(cs), 2), np.float32)
        k = np.zeros((len(cs), len(cs)), np.float32)
        for i, y in enumerate(cs):
            for j, x in enumerate(cs):
                if not self.mask[y, x]:
                    continue
                sl = np.s_[y - size // 2:y + size // 2, x - size // 2:x + size // 2]
                (u, v), resp = cv2.phaseCorrelate(self.ref_hp[sl], warped[sl], hann)
                if resp > 0.1 and np.hypot(u, v) < 8:
                    d[i, j], k[i, j] = (u, v), resp
        if not (k > 0).any():
            return zero, 0.0
        seeing = float(np.hypot(d[..., 0], d[..., 1])[k > 0].mean())
        den = _blur(k, 0.8) + 1e-3
        d = np.stack([_blur(np.ascontiguousarray(d[..., q] * k), 0.8) / den for q in (0, 1)], axis=2)
        mx, my = ((g - float(cs[0])) / float(step) for g in (self.xx, self.yy))
        mx, my = mx.astype(np.float32), my.astype(np.float32)
        return cv2.remap(d, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), seeing


def _combine(cube: np.ndarray, idx: np.ndarray, sigma: float, reject: bool, out: np.ndarray) -> float:
    """Média com rejeição por blocos de linhas. Devolve a % de pixels rejeitados."""
    n = cube.shape[1]
    rows = max(16, int(200 * 1024 * 1024 // (len(idx) * int(np.prod(cube.shape[2:])) * 4)))
    cut = total = 0
    for r in range(0, n, rows):
        b = np.asarray(cube[idx, r:r + rows], np.float32)
        ok = np.isfinite(b)
        total += int(ok.sum())
        with np.errstate(all="ignore"):
            if reject and len(idx) >= 5:
                med = np.nanmedian(b, axis=0)
                mad = 1.4826 * np.nanmedian(np.abs(b - med), axis=0) + 2e-4
                keep = ok & (np.abs(b - med) <= sigma * mad)
                cut += int(ok.sum() - keep.sum())
                ok = keep
            cnt = ok.sum(axis=0)
            out[r:r + rows] = np.where(cnt > 0, np.where(ok, b, 0).sum(axis=0) / np.maximum(cnt, 1), np.nan)
    return cut / total * 100 if total else 0.0


def _fill(img: np.ndarray, radius: float, half: int) -> np.ndarray:
    """Fora da cobertura: nível do céu do próprio canal (sem costura)."""
    n = img.shape[0]
    yy, xx = np.ogrid[0:n, 0:n]
    sky = (xx - half) ** 2 + (yy - half) ** 2 > (1.05 * radius) ** 2
    for c in range(img.shape[2]):
        ch = img[..., c]
        good = sky & np.isfinite(ch)
        ch[~np.isfinite(ch)] = float(np.median(ch[good])) if good.any() else 0.0
    return np.clip(img, 0, None)


def best_single(lights: list[tuple[str, Path]], debayer: str = "mhc") -> tuple[str, np.ndarray, dict]:
    """O frame mais nítido (com disco inteiro, se houver): usado quando não dá para empilhar."""
    best = None
    for fid, path in lights:
        img = _read_linear(path, {}, debayer)
        lum = img.mean(axis=2)
        d = find_disk(lum)
        if d is None:
            continue
        key = (d["cut_pct"] <= CUT_PCT, sharpness(np.ascontiguousarray(lum), lit_mask(lum, d["cx"], d["cy"], d["r"])))
        if best is None or key > best[0]:
            best = (key, fid, img, d)
    if best is None:
        raise StackError("Não encontrei a Lua em nenhum dos lights aceitos. Confira o tipo de processamento (céu profundo?).")
    _, fid, img, d = best
    half = int(d["r"] * MARGIN) // 2 * 2
    return fid, _fill(_crop(img, d, half), d["r"], half), {"radius_px": round(d["r"], 1), "half": half, "cut_pct": d["cut_pct"]}


def _crop(img: np.ndarray, d: dict, half: int) -> np.ndarray:
    import cv2

    n = 2 * half
    m = np.array([[1, 0, half - round(d["cx"])], [0, 1, half - round(d["cy"])]], np.float32)  # inteiro: não reamostra
    return np.stack([cv2.warpAffine(np.ascontiguousarray(img[..., c]), m, (n, n), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT,
                                    borderValue=float("nan")) for c in range(img.shape[2])], axis=2)


def stack_lunar(lights: list[tuple[str, Path]], calibration, work: Path, progress: Progress, sigma: float = 3.0,
                rejection: bool = True, keep_pct: int = KEEP_PCT, debayer: str = "mhc") -> dict:
    """Empilha a Lua. `lights` já vêm de uma só exposição (services/frames/preflight.py)."""
    from .quality import band_stats

    if len(lights) < 2:
        raise StackError("São precisos pelo menos 2 fotos da Lua para empilhar.")
    work.mkdir(parents=True, exist_ok=True)
    progress("Preparando a calibração", 0.02)
    masters = build_masters(calibration, work / "masters") if calibration is not None else {}

    # 1ª passada: disco e nitidez de cada frame.
    info, dropped = [], []
    calibrated: set[Path] = set()
    for i, (fid, path) in enumerate(lights):
        progress(f"Procurando a Lua ({i + 1}/{len(lights)})", 0.05 + 0.3 * i / len(lights))
        try:
            img = _read_linear(path, masters, debayer, calibrated)
        except ValueError as exc:
            dropped.append({"id": fid, "reason": str(exc)})
            continue
        lum = np.ascontiguousarray(img.mean(axis=2))
        d = find_disk(lum)
        if d is None:
            dropped.append({"id": fid, "reason": "a Lua não foi encontrada na foto"})
            continue
        if d["cut_pct"] > CUT_PCT:
            dropped.append({"id": fid, "reason": "Lua cortada na borda da foto"})
            continue
        m = lit_mask(lum, d["cx"], d["cy"], d["r"])
        info.append({"id": fid, "path": path, "disk": d, "q": sharpness(lum, m), "level": float(np.median(lum[m])) if m.any() else 0.0, "ch": img.shape[2]})
    if info:
        r_med = float(np.median([x["disk"]["r"] for x in info]))
        for x in [x for x in info if abs(x["disk"]["r"] / r_med - 1) > 0.05 or x["ch"] != info[0]["ch"] or x["level"] <= 0]:
            dropped.append({"id": x["id"], "reason": "tamanho da Lua diferente dos outros (outra lente ou câmera)"})
            info.remove(x)
    if len(info) < 2:
        raise StackError("Menos de 2 fotos com a Lua inteira: não dá para empilhar.")
    info.sort(key=lambda x: -x["q"])
    keep = len(info) if len(info) <= MIN_KEEP else max(MIN_KEEP, int(np.ceil(len(info) * keep_pct / 100)))
    not_sharp = [x["id"] for x in info[keep:]]
    info = info[:keep]

    radius = float(np.median([x["disk"]["r"] for x in info]))
    half = int(radius * MARGIN) // 2 * 2
    n, ch = 2 * half, info[0]["ch"]
    need = n * n * ch * 2 * len(info) + 512 * 1024 * 1024
    if shutil.disk_usage(work).free < need:
        raise StackError(f"Pouco espaço em disco para empilhar {len(info)} fotos (precisa de ~{need / 1e9:.1f} GB livres).")
    ref = info[0]
    ref_img = _crop(_read_linear(ref["path"], masters, debayer), ref["disk"], half)
    ref_disk = {**ref["disk"], "cx": float(round(ref["disk"]["cx"])), "cy": float(round(ref["disk"]["cy"]))}
    filled = _fill(ref_img.copy(), radius, half)
    lum = np.ascontiguousarray(filled.mean(axis=2))
    mask = lit_mask(lum, half + ref["disk"]["cx"] - ref_disk["cx"], half + ref["disk"]["cy"] - ref_disk["cy"], radius)
    level = float(np.median(lum[mask]))
    aligner = Aligner(filled, half, radius, mask, level)
    cube = np.lib.format.open_memmap(work / "lunar.npy", mode="w+", dtype=np.float16, shape=(len(info), n, n, ch))
    cube[0] = ref_img
    used, stats = [ref["id"]], []
    for i, x in enumerate(info[1:], 1):
        progress(f"Alinhando a superfície ({i + 1}/{len(info)})", 0.35 + 0.45 * i / len(info))
        try:
            a, valid, st = aligner.align(_read_linear(x["path"], masters, debayer), x["disk"])
        except StackError as exc:
            dropped.append({"id": x["id"], "reason": str(exc)})
            continue
        a *= level / max(float(np.median(a.mean(axis=2)[mask])), 1e-6)
        a[~valid] = np.nan
        cube[len(used)] = a
        used.append(x["id"])
        stats.append(st)
    k = len(used)
    if k < 2:
        raise StackError("Nenhuma foto casou com a referência da Lua.")

    progress("Integrando", 0.82)
    out = np.empty((n, n, ch), np.float32)
    rejected = _combine(cube, np.arange(k), sigma, rejection, out)
    out = _fill(out, radius, half)
    progress("Comparando com a melhor foto sozinha", 0.93)
    # Um frame alinhado vizinho dá o ruído de UM frame; as metades do empilhamento dão o ruído do resultado.
    other = np.nan_to_num(np.asarray(cube[1], np.float32)).mean(axis=2)
    h1 = h2 = None
    if k >= 4:
        h1, h2 = np.empty_like(out), np.empty_like(out)
        _combine(cube, np.arange(0, k, 2), sigma, rejection, h1)
        _combine(cube, np.arange(1, k, 2), sigma, rejection, h2)
        h1, h2 = np.nan_to_num(h1).mean(axis=2), np.nan_to_num(h2).mean(axis=2)
    frame_stats = band_stats(lum, lum, other, mask, 2.0)
    stack_lum = np.ascontiguousarray(out.mean(axis=2))
    stack_stats = band_stats(stack_lum, h1, h2, mask, 4.0) if h1 is not None else {**frame_stats, "noise": frame_stats["noise"] / np.sqrt(k)}
    del cube
    (work / "lunar.npy").unlink(missing_ok=True)
    return {
        "image": out, "best_frame": filled, "used": used, "dropped": dropped, "not_sharp": not_sharp, "reference_id": ref["id"],
        "rejected_pct": round(rejected, 3), "masters": {key: True for key in masters} if calibrated else {}, "drizzle": None, "nights": 1, "cosmetic_fixed": None,
        "debayer": debayer, "white_balance": None, "frame_stats": frame_stats, "stack_stats": stack_stats,
        "lunar": {"radius_px": round(radius, 1), "half": half, "keep_pct": keep_pct,
                  "correlation": round(float(np.median([s["cc"] for s in stats])), 3), "seeing_px": round(float(np.median([s["seeing_px"] for s in stats])), 2)},
    }


# ------------------------------------------------------------------ tratamento

def _deconvolve(l: np.ndarray, sigma: float, iters: int) -> np.ndarray:
    """Richardson-Lucy com PSF gaussiana (filtros separáveis: rápido em imagem grande)."""
    base = np.clip(l, 1e-5, None)
    est = base.copy()
    for _ in range(iters):
        est *= _blur(base / np.maximum(_blur(est, sigma), 1e-6), sigma)
    return est


def sharpen(l: np.ndarray, strength: float, noise: float, psf: float = 1.5) -> np.ndarray:
    """Deconvolução leve e realce por escalas, com limiar de ruído na escala fina e trava contra halos: nenhum pixel
    passa dos extremos da vizinhança original além de uma folga pequena."""
    import cv2

    if strength <= 0:
        return l
    x = _deconvolve(l, psf, int(round(4 + 14 * strength)))
    p = x
    add = np.zeros_like(l)
    for s, gain, nz in ((1.0, 0.9, 0.6), (2.0, 0.9, 0.35), (4.0, 0.5, 0.0), (8.0, 0.2, 0.0)):
        q = _blur(p, s)
        d = p - q
        if noise > 0 and nz:
            t = 3 * noise * nz
            d = d * (d * d / (d * d + t * t))   # Wiener simples: o que é do tamanho do ruído não é realçado
        add += gain * strength * d
        p = q
    x = x + add
    k = np.ones((9, 9), np.uint8)
    lo, hi = cv2.erode(l, k), cv2.dilate(l, k)
    slack = 0.15 * (hi - lo)
    return np.clip(x, np.maximum(lo - slack, 0), hi + slack)


def treat(img: np.ndarray, params: dict, progress: Progress | None = None, noise: float = 0.0, scale: float = 1.0,
          region: dict | None = None, psf: float = 1.5) -> tuple[np.ndarray, dict]:
    """Tratamento "Lua": cor neutra, nitidez, exposição pelo disco (sem estourar), contraste, cor mineral e céu preto.

    `noise`: ruído por pixel da imagem de entrada; `scale`: redução da prévia (a nitidez acompanha).
    `region`: {disk, mask, color} já medidos (planetas); sem disco na imagem (mosaico, close), vale a área iluminada."""
    p = progress or (lambda _s, _f: None)
    x = np.clip(img.astype(np.float32), 0, None)
    lum = np.ascontiguousarray(x.mean(axis=2))
    h, w = lum.shape
    d = region["disk"] if region else find_disk(lum)
    close = d is None   # só uma parte da Lua: sem limbo para proteger e, talvez, sem céu para medir
    if close:
        d = {"cx": w / 2, "cy": h / 2, "r": 2.0 * float(np.hypot(w, h))}
    yy, xx = np.ogrid[0:h, 0:w]
    rr2 = (xx - d["cx"]) ** 2 + (yy - d["cy"]) ** 2
    if region:
        mask = region["mask"]
    elif close:
        mask = _blur(lum, 3.0) > 0.3 * float(np.percentile(lum, 99))
    else:
        mask = lit_mask(lum, d["cx"], d["cy"], d["r"])
    if mask.sum() < 50:
        raise StackError("Não encontrei uma área iluminada nesta imagem. Use um preset de céu profundo.")
    sky = rr2 > (1.05 * d["r"]) ** 2
    if close:
        sky = (lum > 0) & (_blur(lum, 3.0) < 0.05 * float(np.percentile(lum, 99)))
    elif sky.sum() < 50:
        sky = lum <= np.percentile(lum, 5)
    report: dict = {"method": "lunar", "gradient": "none", "denoise": "none", "color_calibration": "none"}
    p("Neutralizando a cor", 0.15)
    if sky.sum() >= 50:   # close sem céu: não há preto de referência para descontar
        x = np.clip(x - np.median(x[sky], axis=0), 0, None)
    target = (region or {}).get("color") or (1.0, 1.0, 1.0)
    if x.shape[2] == 3 and not (region and not region.get("color")):
        med = np.median(x[mask], axis=0)
        factors = float(med.mean()) / np.maximum(med, 1e-6) * np.asarray(target) / float(np.mean(target))
        x = x * factors.astype(np.float32)
        report["color_factors"] = [round(float(f / factors[1]), 3) for f in factors]
        report["color_calibration"] = "typical" if region else "lunar"
    if params["denoise"] != "none" and params["denoise_strength"] > 0:
        p("Reduzindo o ruído", 0.3)
        from .process import denoise

        top0 = max(float(np.percentile(x, 99.9)), 1e-6)
        x, report["denoise"] = denoise(np.clip(x / top0, 0, 1), "wavelet", float(params["denoise_strength"]))
        x = x * top0
    p("Recuperando a nitidez", 0.5)
    lum = np.ascontiguousarray(x.mean(axis=2))
    amount = float(params["deconvolution"]) * float(np.clip(scale, 0.35, 1.0))
    sharp = sharpen(lum, amount, noise, psf)
    # Cor falsa no limbo (aberração cromática): a cor some aos poucos na borda, onde não há informação confiável.
    ratio = (sharp / np.maximum(lum, 1e-5))[..., None]
    rr = np.sqrt(rr2, dtype=np.float32)
    keep_color = np.clip((0.985 * d["r"] - rr) / max(0.03 * d["r"], 1.0), 0, 1)[..., None]
    if x.shape[2] == 3:
        chroma = np.stack([_blur(np.ascontiguousarray(x[..., c] - lum), 2.0) for c in range(3)], axis=2)
        x = lum[..., None] + chroma * keep_color
    x = np.clip(x * ratio, 0, None)
    p("Ajustando o brilho sem estourar", 0.7)
    white = float(np.percentile(sharp[mask], 99.7))
    x = x * ((0.62 + 0.4 * float(params["stretch"])) / max(white, 1e-6))
    l = x.mean(axis=2, keepdims=True)
    knee = 0.75
    soft = np.where(l > knee, knee + (1 - knee) * np.tanh((l - knee) / (1 - knee)), l)  # ombro: as crateras claras não estouram
    x = np.clip(x * soft / np.maximum(l, 1e-6), 0, 1)
    y = to_srgb(x)
    p("Contraste e cor", 0.85)
    if params["local_contrast"] > 0:
        m = np.ascontiguousarray(y.mean(axis=2))
        base = _blur(m, float(np.clip(d["r"] / 25, 4.0, 80.0)))
        local = np.clip(m + float(params["local_contrast"]) * 0.8 * (m - base) * keep_color[..., 0], 0, 1)
        y = y * (local / np.maximum(m, 1e-4))[..., None]
    m = np.clip(y.mean(axis=2, keepdims=True), 0, 1)
    curve = np.clip(m + float(params["contrast"]) * 4 * (m - 0.5) * m * (1 - m), 0, 1)
    y = y * (curve / np.maximum(m, 1e-4))
    if y.shape[2] == 3:
        m = y.mean(axis=2, keepdims=True)
        y = m + (y - m) * float(params["saturation"])
    report["radius_px"] = None if close else round(d["r"], 1)
    return np.clip(y, 0, 1).astype(np.float32), report
