"""Adaptador próprio para os modelos ONNX do GraXpert (gradiente e denoise). USO NÃO COMERCIAL (CC BY-NC-SA 4.0):
só carrega com LICENSE_MODE=personal (`require_noncommercial`). Os modelos NÃO vêm no repositório nem na imagem.

Onde colocar (pasta `models/` da raiz do projeto, montada em /models nos workers, fora do Git):
    models/graxpert/bge/<versão>/model.onnx        extração de gradiente
    models/graxpert/denoise/<versão>/model.onnx    denoise
Os arquivos são os mesmos que o próprio GraXpert baixa na pasta de dados dele (bge-ai-models/<versão>/model.onnx e
denoise-ai-models/<versão>/model.onnx). Usamos a versão mais alta encontrada.

Contrato de entrada e saída dos modelos (tensor "gen_input_image", NHWC float32, 3 canais, blocos de 256 px,
normalização por canal (x - mediana) / MAD · 0,04): implementado aqui de forma independente.
Se o modelo não existir, quem chama cai para o método estatístico.
"""
import re
from pathlib import Path

import numpy as np

from ...core.config import settings
from ...core.license_mode import require_noncommercial

INPUT = "gen_input_image"
SCALE = 0.04
TILE, STRIDE = 256, 128


def model_path(kind: str) -> Path | None:
    """Caminho do model.onnx mais recente de `kind` ("bge" ou "denoise"), ou None."""
    base = Path(settings.MODELS_DIR) / "graxpert" / kind
    if not base.is_dir():
        return None
    versions = [d for d in base.iterdir() if d.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+", d.name) and (d / "model.onnx").is_file()]
    if not versions:
        return None
    best = max(versions, key=lambda d: tuple(int(x) for x in d.name.split(".")))
    return best / "model.onnx"


def available(kind: str) -> bool:
    from ...core.license_mode import noncommercial_allowed

    return noncommercial_allowed() and model_path(kind) is not None


def _session(kind: str):
    require_noncommercial("graxpert-models")
    path = model_path(kind)
    if path is None:
        raise FileNotFoundError(f"Modelo do GraXpert ({kind}) não encontrado em {settings.MODELS_DIR}/graxpert/{kind}/")
    import onnxruntime as ort

    return ort.InferenceSession(str(path), providers=["CPUExecutionProvider"]), path


def _as3(img: np.ndarray) -> np.ndarray:
    return np.repeat(img, 3, axis=2) if img.shape[2] == 1 else img


def background(img: np.ndarray) -> np.ndarray:
    """Modelo de fundo (H, W, C) do mesmo tamanho da imagem linear: a imagem inteira reduzida a 240 px + borda de 8."""
    import cv2

    sess, _ = _session("bge")
    h, w, c = img.shape
    pad = 8
    small = np.dstack([cv2.resize(ch, (TILE - 2 * pad, TILE - 2 * pad), interpolation=cv2.INTER_AREA) for ch in np.moveaxis(_as3(img), -1, 0)])
    small = np.pad(small, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    med = np.median(small, axis=(0, 1))
    mad = np.maximum(np.median(np.abs(small - med), axis=(0, 1)), 1e-6)
    x = np.clip((small - med) / mad * SCALE, -1.0, 1.0).astype(np.float32)
    out = sess.run(None, {INPUT: x[None]})[0][0]
    bg = out / SCALE * mad + med
    bg = cv2.GaussianBlur(bg[pad:-pad, pad:-pad].astype(np.float32), (0, 0), 3.0)
    full = np.dstack([cv2.resize(bg[..., i], (w, h), interpolation=cv2.INTER_LINEAR) for i in range(3)])
    return full[..., :1] if c == 1 else full


def denoise(img: np.ndarray, progress=None) -> np.ndarray:
    """Denoise por blocos de 256 px com passo de 128 (usa só o miolo de cada bloco). Imagem em [0, 1]."""
    sess, path = _session("denoise")
    threshold = 1.0 if any(v in str(path) for v in ("1.0.0", "1.1.0")) else 10.0
    h, w, c = img.shape
    x3 = _as3(img).astype(np.float32)
    med = np.median(x3[::4, ::4], axis=(0, 1))
    mad = np.maximum(np.median(np.abs(x3[::4, ::4] - med), axis=(0, 1)), 1e-6)
    off = (TILE - STRIDE) // 2
    ph = (h // STRIDE + 1) * STRIDE
    pw = (w // STRIDE + 1) * STRIDE
    padded = np.pad(x3, ((off, ph - h + off), (off, pw - w + off), (0, 0)), mode="reflect")
    out = np.zeros((ph, pw, 3), np.float32)
    coords = [(i, j) for i in range(0, ph, STRIDE) for j in range(0, pw, STRIDE)]
    batch = 4
    for b in range(0, len(coords), batch):
        chunk = coords[b:b + batch]
        raw = np.stack([(padded[i:i + TILE, j:j + TILE] - med) / mad * SCALE for i, j in chunk]).astype(np.float32)
        pred = sess.run(None, {INPUT: np.clip(raw, -threshold, threshold)})[0]
        pred = np.where(raw < threshold, pred, raw) / SCALE * mad + med
        for (i, j), tile in zip(chunk, pred):
            out[i:i + STRIDE, j:j + STRIDE] = tile[off:off + STRIDE, off:off + STRIDE]
        if progress:
            progress(min(1.0, (b + batch) / len(coords)))
    res = np.clip(out[:h, :w], 0, 1)
    return res[..., :1] if c == 1 else res
