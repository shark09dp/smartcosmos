"""Mosaico da Lua: junta fotos que pegaram só partes dela (tele longa, Lua cortada) numa imagem inteira.

1. pontos característicos (SIFT, livre de patente desde 2020) em cada foto, na escala reduzida;
2. pares que se sobrepõem: transformação de semelhança por RANSAC;
3. ajuste conjunto de todas as fotos por mínimos quadrados (o erro não se acumula de foto em foto);
4. brilho igualado nas áreas em comum e emenda suave, com mais peso para o centro de cada foto e para as mais nítidas.
Nada é inventado: onde nenhuma foto cobre, fica preto.
"""
from collections import deque
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .lunar import _blur, _read_linear, sharpness
from .stack import StackError, build_masters

Progress = Callable[[str, float], None]
WORK_SIDE = 1600
MAX_PANELS = 40
MIN_INLIERS = 30
MAX_PIXELS = 90_000_000
SCALE_TOL = 0.04


def _prepare(lum: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Imagem de 8 bits com o contraste local normalizado (terminador e mares ficam comparáveis) e máscara iluminada."""
    import cv2

    g = np.sqrt(np.clip(lum / max(float(np.percentile(lum, 99.7)), 1e-6), 0, 1))
    mask = (_blur(g, 3) > 0.25).astype(np.uint8)
    mask = cv2.erode(mask, np.ones((13, 13), np.uint8))   # o limbo contra o céu não é detalhe do solo
    hp = g - _blur(g, 25)
    std = np.sqrt(_blur(hp * hp, 25)) + 0.01
    return np.clip(128 + 45 * hp / std, 0, 255).astype(np.uint8), mask * 255


def _match(a: dict, b: dict) -> tuple[np.ndarray, np.ndarray] | None:
    import cv2

    if a["des"] is None or b["des"] is None or min(len(a["des"]), len(b["des"])) < MIN_INLIERS:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(a["des"], b["des"], k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < MIN_INLIERS:
        return None
    pa, pb = a["pts"][[m.queryIdx for m in good]], b["pts"][[m.trainIdx for m in good]]
    m, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=4000)
    if m is None or int(inl.sum()) < MIN_INLIERS or abs(np.hypot(m[0, 0], m[1, 0]) - 1) > SCALE_TOL:
        return None
    ok = inl.ravel().astype(bool)
    return pa[ok], pb[ok]


def _solve(n: int, root: int, links: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]], members: list[int]) -> dict[int, np.ndarray]:
    """Semelhança (a, b, tx, ty) de cada foto para o plano da foto raiz, todas juntas: |T_i p - T_j q| mínimo."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import lsqr

    col = {m: 4 * k for k, m in enumerate(x for x in members if x != root)}
    ri, ci, vals, rhs, row = [], [], [], [], 0

    def put(i, p, sign):
        nonlocal rhs
        x, y = p[:, 0], p[:, 1]
        r = row + 2 * np.arange(len(p))
        if i == root:
            rhs[-1][0::2] -= sign * x
            rhs[-1][1::2] -= sign * y
            return
        c, one = col[i], np.ones(len(p))
        for rows, k, v in ((r, 0, x), (r, 1, -y), (r, 2, one), (r + 1, 0, y), (r + 1, 1, x), (r + 1, 3, one)):
            ri.append(rows), ci.append(np.full(len(p), c + k)), vals.append(sign * v)

    rng = np.random.default_rng(3)
    for (i, j), (p, q) in links.items():
        if i not in members or j not in members:
            continue
        s = rng.permutation(len(p))[:120]
        p, q = p[s].astype(np.float64), q[s].astype(np.float64)
        rhs.append(np.zeros(2 * len(p)))
        put(i, p, 1.0)
        put(j, q, -1.0)
        row += 2 * len(p)
    out = {root: np.eye(3)}
    if col:
        a = coo_matrix((np.concatenate(vals), (np.concatenate(ri), np.concatenate(ci))), shape=(row, 4 * len(col))).tocsr()
        scale = np.tile([1e-3, 1e-3, 1.0, 1.0], len(col))   # coordenadas ~1000: colunas na mesma ordem de grandeza
        x = lsqr(a.multiply(scale).tocsr(), np.concatenate(rhs), atol=1e-12, btol=1e-12, iter_lim=20_000)[0] * scale
        for m, c in col.items():
            sa, sb, tx, ty = x[c:c + 4]
            out[m] = np.array([[sa, -sb, tx], [sb, sa, ty], [0, 0, 1]])
    return out


def stack_mosaic(lights: list[tuple[str, Path]], calibration, work: Path, progress: Progress, debayer: str = "mhc") -> dict:
    import cv2

    if len(lights) < 2:
        raise StackError("São precisas pelo menos 2 fotos que se sobreponham para montar o mosaico.")
    masters = build_masters(calibration, work / "masters") if calibration is not None else {}
    calibrated: set[Path] = set()
    dropped, panels = [], []
    sift = cv2.SIFT_create(nfeatures=3500, contrastThreshold=0.02)
    for k, (fid, path) in enumerate(lights):
        progress(f"Procurando pontos em comum ({k + 1}/{len(lights)})", 0.02 + 0.3 * k / len(lights))
        try:
            img = _read_linear(path, masters, debayer, calibrated)
        except ValueError as exc:
            dropped.append({"id": fid, "reason": str(exc)})
            continue
        h, w, c = img.shape
        lum = np.ascontiguousarray(img.mean(axis=2))
        f = min(1.0, WORK_SIDE / max(h, w))
        small = cv2.resize(lum, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else lum
        g, mask = _prepare(small)
        kp, des = sift.detectAndCompute(g, mask)
        lit = mask > 0
        if len(kp) < MIN_INLIERS:
            dropped.append({"id": fid, "reason": "sem detalhe suficiente da Lua para encaixar"})
            continue
        panels.append({"id": fid, "path": path, "shape": (h, w, c), "f": f, "pts": np.array([p.pt for p in kp], np.float64), "des": des,
                       "lum": small, "lit": lit, "area": float(lit.sum()) / (f * f), "q": sharpness(small, lit)})
    if panels:
        ref_shape = max(({p["shape"] for p in panels}), key=lambda s: sum(p["shape"] == s for p in panels))
        dropped += [{"id": p["id"], "reason": "tamanho diferente das outras fotos"} for p in panels if p["shape"] != ref_shape]
        panels = [p for p in panels if p["shape"] == ref_shape]
    if len(panels) > MAX_PANELS:
        panels.sort(key=lambda p: -p["q"])
        dropped += [{"id": p["id"], "reason": f"o mosaico usa até {MAX_PANELS} fotos, as mais nítidas"} for p in panels[MAX_PANELS:]]
        panels = panels[:MAX_PANELS]
    n = len(panels)
    links: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    for k, (i, j) in enumerate(pairs):
        if k % 10 == 0:
            progress(f"Encaixando as fotos ({k + 1}/{len(pairs)})", 0.32 + 0.28 * k / max(len(pairs), 1))
        m = _match(panels[i], panels[j])
        if m:
            links[i, j] = m
    # Maior grupo de fotos ligadas entre si; a raiz é a mais conectada.
    near: dict[int, set[int]] = {i: set() for i in range(n)}
    for i, j in links:
        near[i].add(j)
        near[j].add(i)
    group: list[int] = []
    for i in range(n):
        if i in group:
            continue
        seen, queue = {i}, deque([i])
        while queue:
            for x in near[queue.popleft()] - seen:
                seen.add(x)
                queue.append(x)
        if len(seen) > len(group):
            group = sorted(seen)
    if len(group) < 2:
        raise StackError("As fotos não se encaixam: elas precisam ter partes da Lua em comum (sobreposição de 20% ou mais).")
    dropped += [{"id": panels[i]["id"], "reason": "não se encaixa nas outras fotos"} for i in range(n) if i not in group]
    root = max(group, key=lambda i: sum(len(v[0]) for k, v in links.items() if i in k))
    t = _solve(n, root, links, group)
    err = [np.hypot(*((p @ t[i][:2, :2].T + t[i][:2, 2]) - (q @ t[j][:2, :2].T + t[j][:2, 2])).T) for (i, j), (p, q) in links.items() if i in t and j in t]
    f = panels[root]["f"]
    residual = float(np.median(np.concatenate(err))) / f
    if residual > 6:
        raise StackError("As fotos não se encaixam com precisão (campos ou distâncias focais diferentes).")

    # Escala cheia e tela que cobre todas as fotos.
    h, w, ch = panels[root]["shape"]
    full = {}
    for i in group:
        m = t[i].copy()
        m[:2, 2] /= f   # escala reduzida -> pixels do sensor
        full[i] = m
    corners = np.array([[0, 0, 1], [w - 1, 0, 1], [0, h - 1, 1], [w - 1, h - 1, 1]], np.float64).T
    pts = np.concatenate([(full[i] @ corners)[:2].T for i in group])
    lo, hi = np.floor(pts.min(0)), np.ceil(pts.max(0))
    cw, chh = int(hi[0] - lo[0]) + 1, int(hi[1] - lo[1]) + 1
    k = min(1.0, float(np.sqrt(MAX_PIXELS / (cw * chh))))
    shift = np.array([[k, 0, -lo[0] * k], [0, k, -lo[1] * k], [0, 0, 1]])
    cw, chh = int(np.ceil(cw * k)), int(np.ceil(chh * k))

    gains = _gains(panels, group, t, links)
    top = max(panels[i]["q"] for i in group)
    acc, weight = np.zeros((chh, cw, ch), np.float32), np.zeros((chh, cw), np.float32)
    covered = np.zeros((chh, cw), np.uint8)
    edge = np.minimum(np.minimum(np.arange(w) + 1, w - np.arange(w))[None, :], np.minimum(np.arange(h) + 1, h - np.arange(h))[:, None]).astype(np.float32)
    feather = np.clip(edge / (0.25 * min(h, w)), 0, 1) ** 2 + 1e-4
    for z, i in enumerate(group):
        progress(f"Montando o mosaico ({z + 1}/{len(group)})", 0.62 + 0.3 * z / len(group))
        img = _read_linear(panels[i]["path"], masters, debayer) * gains[i]
        m = shift @ full[i]
        box = (m @ corners)[:2]
        x0, y0 = (int(v) for v in np.maximum(np.floor(box.min(1)), 0))
        x1, y1 = min(int(np.ceil(box[0].max())) + 1, cw), min(int(np.ceil(box[1].max())) + 1, chh)
        local = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64) @ m
        size = (x1 - x0, y1 - y0)
        wt = cv2.warpAffine(feather, local[:2], size, flags=cv2.INTER_LINEAR) * (panels[i]["q"] / top) ** 4
        for c in range(ch):
            acc[y0:y1, x0:x1, c] += wt * cv2.warpAffine(np.ascontiguousarray(img[..., c]), local[:2], size, flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        weight[y0:y1, x0:x1] += wt
        covered[y0:y1, x0:x1] += (wt > 0).astype(np.uint8)
    image = np.clip(acc / np.maximum(weight, 1e-9)[..., None], 0, None)
    image[weight <= 0] = 0
    lum = np.ascontiguousarray(image.mean(axis=2))
    lit = _blur(lum, 3) > 0.06 * float(np.percentile(lum[weight > 0], 99.7))
    image, lit = _trim(image, lit)
    best = max(group, key=lambda i: (panels[i]["area"], panels[i]["q"]))
    best_img = np.clip(_read_linear(panels[best]["path"], masters, debayer) * gains[best], 0, None)
    best_lum = _blur(np.ascontiguousarray(best_img.mean(axis=2)), 3)
    best_area = float((best_lum > 0.06 * float(np.percentile(lum[lum > 0], 99.7))).sum()) * k * k
    return {
        "image": image, "best_frame": best_img, "used": [panels[i]["id"] for i in group], "dropped": dropped, "not_sharp": [],
        "reference_id": panels[root]["id"], "rejected_pct": 0.0, "masters": {key: True for key in masters} if calibrated else {}, "drizzle": None,
        "nights": 1, "cosmetic_fixed": None, "debayer": debayer, "white_balance": None, "noise_gain": None,
        "mosaic": {"panels": len(group), "area_gain": round(float(lit.sum()) / max(best_area, 1.0), 2), "residual_px": round(residual, 2),
                   "overlap_max": int(covered.max()), "scale": round(k, 3)},
    }


def _gains(panels: list[dict], group: list[int], t: dict[int, np.ndarray], links: dict) -> dict[int, float]:
    """Ganho de brilho por foto (mínimos quadrados em log), pelo nível em volta dos pontos em comum."""
    idx = {i: k for k, i in enumerate(group)}
    rows, rhs = [], []

    def level(p, xy):
        s = p.setdefault("smooth", _blur(p["lum"], 4))
        x, y = np.clip(np.rint(xy).astype(int).T, 0, np.array([[s.shape[1] - 1], [s.shape[0] - 1]]))
        return s[y, x]

    for (i, j), (p, q) in links.items():
        if i in idx and j in idx:
            a, b = level(panels[i], p), level(panels[j], q)
            ok = (a > 1e-4) & (b > 1e-4)
            if ok.sum() >= 10:
                r = np.zeros(len(group))
                r[idx[i]], r[idx[j]] = 1, -1
                rows.append(r * np.sqrt(ok.sum()))
                rhs.append(float(np.median(np.log(b[ok] / a[ok]))) * np.sqrt(ok.sum()))
    rows.append(np.ones(len(group)))
    rhs.append(0.0)
    sol = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0]
    return {i: float(np.exp(np.clip(sol[idx[i]], -2.5, 2.5))) for i in group}


def _trim(image: np.ndarray, lit: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Corta o céu que sobra, deixando uma margem de 6% em volta da Lua."""
    ys, xs = np.where(lit.any(axis=1))[0], np.where(lit.any(axis=0))[0]
    if not len(ys) or not len(xs):
        return image, lit
    pad = int(0.06 * max(ys[-1] - ys[0], xs[-1] - xs[0]))
    s = np.s_[max(ys[0] - pad, 0):ys[-1] + pad + 1, max(xs[0] - pad, 0):xs[-1] + pad + 1]
    return image[s], lit[s]


def compare_mosaic(info: dict) -> dict:
    """O mosaico ganha quando mostra mais Lua que a melhor foto."""
    gain = info["area_gain"]
    ok = gain >= 1.05
    text = f"{info['panels']} fotos encaixadas mostram {gain:.2f}x a área da melhor foto".replace(".", ",")
    return {"winner": "stack" if ok else "frame", "noise_gain": None, "detail_ratio": None, "snr_gain": None,
            "reasons": [text] if ok else ["o mosaico não mostra mais Lua que a melhor foto"]}
