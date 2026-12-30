"""Avaliação visual: a IA OLHA a foto tratada e sugere ajustes; quem aplica é o nosso algoritmo, e só se a pessoa quiser.

- Vão três imagens reduzidas, sem EXIF: a tratada, a mesma cena sem tratamento e um recorte em 100%. Nunca local, nome de
  arquivo nem número de série (docs/DECISOES.md D-012).
- A resposta é um JSON com esquema fixo. `parse` só aceita parâmetros que existem no preset, dentro da faixa e com um passo
  máximo: uma sugestão absurda da IA vira, no pior caso, uma prévia um pouco diferente.
"""
import io
import json
from pathlib import Path

from .imaging_options import PRESETS

SIDE = 1400
CROP = 768
# parâmetro: (mínimo, máximo, passo máximo por avaliação, nome na tela)
RANGES = {
    "deconvolution": (0, 1, 0.3, "Nitidez"), "stretch": (0, 1, 0.25, "Brilho"), "local_contrast": (0, 1, 0.3, "Contraste local"),
    "contrast": (0, 0.6, 0.2, "Contraste"), "saturation": (0, 2.5, 0.5, "Saturação"), "denoise_strength": (0, 1, 0.3, "Redução de ruído"),
    "background_level": (0.03, 0.3, 0.05, "Nível do fundo"), "star_reduction": (0, 1, 0.3, "Redução de estrelas"),
    "hdr": (0, 1, 0.3, "HDR (núcleos)"), "scnr": (0, 1, 0.5, "Remoção do verde"), "gradient_strength": (0, 1, 0.4, "Força do gradiente"),
}
SURFACE = ("deconvolution", "stretch", "local_contrast", "contrast", "saturation", "denoise_strength")

SYSTEM = (
    "Você avalia fotos de astronomia amadora com olhar técnico e honesto, falando com um iniciante em português do Brasil. "
    "Compare a imagem 1 (tratada) com a imagem 2 (mesma cena sem tratamento); a imagem 3 é um recorte da tratada em tamanho real. "
    "Aponte só defeitos que você VÊ: halos, bordas duplas, cor falsa, granulado, áreas estouradas, aspecto artificial, borrão, "
    "gradiente, emendas. Se a foto está boa, diga isso e não invente defeito. Não identifique crateras ou objetos pelo nome se não "
    "tiver certeza. Sugira mudança só nos ajustes listados, em passos pequenos, e só quando ela corrige um defeito visto. "
    "Textos curtos, sem jargão sem explicação."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "2 a 3 frases sobre o resultado"},
        "score": {"type": "integer", "description": "nota de 0 a 10"},
        "better": {"type": "string", "enum": ["tratada", "sem_tratamento", "iguais"]},
        "strengths": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
        "issues": {"type": "array", "maxItems": 5, "items": {
            "type": "object",
            "properties": {"title": {"type": "string"}, "where": {"type": "string"}, "severity": {"type": "string", "enum": ["leve", "media", "grave"]}, "detail": {"type": "string"}},
            "required": ["title", "where", "severity", "detail"]}},
        "adjustments": {"type": "array", "maxItems": 4, "items": {
            "type": "object",
            "properties": {"param": {"type": "string"}, "value": {"type": "number"}, "reason": {"type": "string"}},
            "required": ["param", "value", "reason"]}},
        "next_capture": {"type": "string", "description": "uma dica para a próxima captura"},
    },
    "required": ["summary", "score", "better", "strengths", "issues", "adjustments", "next_capture"],
}


def allowed(preset: str) -> list[str]:
    return [k for k in RANGES if preset not in ("lunar", "planet") or k in SURFACE]


def build_prompt(preset: str, params: dict, subject: str | None, quality: dict | None) -> str:
    facts = {
        "alvo": subject, "preset": preset,
        "ajustes_atuais": {k: {"valor": params.get(k), "min": RANGES[k][0], "max": RANGES[k][1], "nome": RANGES[k][3]} for k in allowed(preset)},
        "reducao_de_ruido_ligada": params.get("denoise") != "none",
        "conferencia_automatica": (quality or {}).get("issues") or "sem defeitos medidos",
    }
    return ("Avalie a foto tratada. Em `adjustments`, use só os nomes de `ajustes_atuais` (campo `param`) e o novo valor.\n\n"
            + json.dumps(facts, ensure_ascii=False, indent=1))


def images(after: Path, before: Path) -> list[bytes]:
    """JPEGs novos (sem metadados) da tratada, da original e do centro da tratada em 100%."""
    from PIL import Image

    def jpeg(im) -> bytes:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        return buf.getvalue()

    out = []
    with Image.open(after) as im:
        full = im.convert("RGB")
    for src in (full, before):
        if not isinstance(src, Image.Image):
            with Image.open(src) as im:
                src = im.convert("RGB")
        small = src.copy()
        small.thumbnail((SIDE, SIDE), Image.Resampling.LANCZOS)
        out.append(jpeg(small))
    w, h = full.size
    x, y = max(0, (w - CROP) // 2), max(0, (h - CROP) // 2)
    out.append(jpeg(full.crop((x, y, min(w, x + CROP), min(h, y + CROP)))))
    return out


def parse(text: str, preset: str, params: dict) -> dict:
    """Valida a resposta. ValueError se não for o JSON esperado."""
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json")
    start, end = raw.find("{"), raw.rfind("}")
    data = json.loads(raw[start:end + 1]) if start >= 0 else None
    if not isinstance(data, dict) or not str(data.get("summary") or "").strip():
        raise ValueError("resposta fora do formato")

    def text_of(v, n=400) -> str:
        return str(v or "").strip()[:n]

    def items(key, n) -> list:
        v = data.get(key)
        return [x for x in v if x][:n] if isinstance(v, list) else []

    base = {**PRESETS.get(preset, PRESETS["natural"]), **params}
    ok, adjustments, new = allowed(preset), [], {}
    for a in items("adjustments", 6):
        k = a.get("param") if isinstance(a, dict) else None
        if k not in ok or k in new:
            continue
        lo, hi, step, label = RANGES[k]
        cur = float(base.get(k) or 0)
        try:
            v = float(a.get("value"))
        except (TypeError, ValueError):
            continue
        if v != v:
            continue
        v = round(min(max(v, lo, cur - step), hi, cur + step), 2)
        if abs(v - cur) < 0.02:
            continue
        new[k] = v
        adjustments.append({"param": k, "label": label, "current": round(cur, 2), "value": v, "reason": text_of(a.get("reason"), 240)})
    if "denoise_strength" in new and base.get("denoise") == "none" and new["denoise_strength"] > 0:
        new["denoise"] = "wavelet"
    try:
        score = min(max(int(data.get("score")), 0), 10)
    except (TypeError, ValueError):
        score = None
    return {
        "summary": text_of(data["summary"], 900), "score": score,
        "better": data.get("better") if data.get("better") in ("tratada", "sem_tratamento", "iguais") else None,
        "strengths": [text_of(x, 200) for x in items("strengths", 3)],
        "issues": [{"title": text_of(x.get("title"), 80), "where": text_of(x.get("where"), 80), "detail": text_of(x.get("detail"), 300),
                    "severity": x.get("severity") if x.get("severity") in ("leve", "media", "grave") else "leve"}
                   for x in items("issues", 5) if isinstance(x, dict)],
        "adjustments": adjustments, "params": new, "next_capture": text_of(data.get("next_capture"), 300),
    }
