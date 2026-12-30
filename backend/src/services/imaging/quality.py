"""Garantia de qualidade: o resultado não pode ser pior que a foto sozinha.

- `band_stats`: ruído e detalhe REAL (o que se repete em duas amostras independentes) por escala. Nitidez medida numa
  foto só confunde ruído com detalhe, e aí o frame ruidoso pareceria sempre "mais nítido" que o empilhamento.
- `compare`: decide entre o empilhamento e a melhor foto antes do tratamento.
- `check_render`: defeitos visíveis da imagem pronta (estouro, preto cortado, cor falsa), comparada com a foto original.
"""
import numpy as np

BANDS = ((1.6, 3.2), (3.2, 6.4))
MIN_SNR_GAIN = 1.15     # ganho líquido mínimo (ruído x detalhe) para preferir o empilhamento
MIN_DETAIL = 0.7        # perda máxima de detalhe aceitável
MIN_ALIGNED = 0.25      # menos que isso dos frames alinhados: empilhamento suspeito


def _blur(x, s):
    import cv2

    return cv2.GaussianBlur(np.ascontiguousarray(x, np.float32), (0, 0), s)


def _robust(x: np.ndarray) -> float:
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


def band_stats(img: np.ndarray, a: np.ndarray, b: np.ndarray, mask: np.ndarray, var_div: float) -> dict:
    """`a` e `b`: duas amostras independentes da mesma cena. var(a-b)/var_div = variância do ruído de `img`
    (2 para dois frames; 4 para as metades de um empilhamento). Valores relativos ao nível médio da área medida."""
    level = max(float(np.mean(img[mask])), 1e-6)
    diff = np.ascontiguousarray(a - b, np.float32)
    fine = (_blur(diff, 0.8) - _blur(diff, 3.0))[mask]
    out = {"noise": _robust(fine) / np.sqrt(var_div) / level, "detail": []}
    for s1, s2 in BANDS:
        total = float(np.var((_blur(img, s1) - _blur(img, s2))[mask]))
        noise = float(np.var((_blur(diff, s1) - _blur(diff, s2))[mask])) / var_div
        out["detail"].append(float(np.sqrt(max(total - noise, 0.02 * total))) / level)
    return out


def compare(stack: dict, frame: dict, used: int, tried: int) -> dict:
    noise_gain = frame["noise"] / max(stack["noise"], 1e-9)
    detail = float(np.mean([s / max(f, 1e-9) for s, f in zip(stack["detail"], frame["detail"])]))
    snr = noise_gain * detail
    reasons = []
    if snr < MIN_SNR_GAIN:
        reasons.append("o empilhamento não ganhou qualidade sobre a melhor foto")
    if detail < MIN_DETAIL:
        reasons.append(f"o empilhamento perdeu {round((1 - detail) * 100)}% do detalhe")
    if used < max(2, MIN_ALIGNED * tried):
        reasons.append(f"só {used} de {tried} fotos alinharam")
    return {"winner": "frame" if reasons else "stack", "noise_gain": round(noise_gain, 2), "detail_ratio": round(detail, 2),
            "snr_gain": round(snr, 2), "reasons": reasons or [f"ruído {noise_gain:.1f}x menor, com {round(detail * 100)}% do detalhe da melhor foto".replace(".", ",", 1)]}


def compare_deep(noise_gain: float, used: int, tried: int) -> dict:
    """Céu profundo: o ganho de ruído já é medido no empilhamento; o alinhamento precisa ter pego a maioria."""
    reasons = []
    if noise_gain < MIN_SNR_GAIN:
        reasons.append("o ruído não caiu em relação à melhor foto")
    if used < max(2, MIN_ALIGNED * tried):
        reasons.append(f"só {used} de {tried} fotos alinharam")
    return {"winner": "frame" if reasons else "stack", "noise_gain": noise_gain, "detail_ratio": None, "snr_gain": noise_gain,
            "reasons": reasons or [f"ruído {noise_gain:.1f}x menor que o de uma foto".replace(".", ",", 1)]}


def check_render(final: np.ndarray, before: np.ndarray, disk: dict | None = None) -> dict:
    """Mede a imagem pronta. `before`: a foto sem tratamento no mesmo enquadramento. `issues` vazio = pode entregar."""
    lum = final.mean(axis=2)
    issues = []
    h, w = lum.shape
    if disk:
        yy, xx = np.ogrid[0:h, 0:w]
        rr2 = (xx - disk["cx"]) ** 2 + (yy - disk["cy"]) ** 2
        area = rr2 < (0.97 * disk["r"]) ** 2
        rim = (rr2 > (0.97 * disk["r"]) ** 2) & (rr2 < (1.03 * disk["r"]) ** 2)
        sky = rr2 > (1.06 * disk["r"]) ** 2
    else:
        area, rim, sky = np.ones((h, w), bool), None, None
    clipped = float(np.mean(lum[area] > 0.985)) * 100
    base = float(np.mean(before.mean(axis=2)[area] > 0.985)) * 100 if before.shape[:2] == final.shape[:2] else 0.0
    out = {"clipped_pct": round(clipped, 3), "clipped_before_pct": round(base, 3)}
    if clipped > max(1.0, 2 * base + 0.5):
        issues.append(f"{clipped:.1f}% da imagem estourada".replace(".", ","))
    if final.shape[2] == 3:
        sat = final.max(axis=2) - final.min(axis=2)
        if rim is not None and rim.any():
            out["rim_color"] = round(float(np.percentile(sat[rim], 95)), 3)
            if out["rim_color"] > 0.3:
                issues.append("cor falsa na borda da Lua")
        zone = sky if sky is not None and sky.any() else lum <= np.median(lum)
        out["background_color"] = round(float(np.median(sat[zone])), 3)
        if out["background_color"] > 0.12:
            issues.append("fundo do céu colorido")
    if sky is not None and sky.any():
        out["sky_level"] = round(float(np.median(lum[sky])), 3)
        if out["sky_level"] > 0.12:
            issues.append("céu acinzentado")
    out["issues"] = issues
    return out
