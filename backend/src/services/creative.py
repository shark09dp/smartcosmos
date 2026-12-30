"""Modo criativo: peças para compartilhar, separadas do resultado científico (docs/DECISOES.md D-012).

A IA nunca redesenha o astro:
- card: a foto real é recortada e colada pelo nosso código sobre um fundo. O fundo é um degradê nosso (sem IA, sem custo)
  ou uma arte gerada por IA, que é pedida sem Lua, planetas nem texto. O texto é escrito por nós, com acentos certos;
- cleanup: a pessoa marca fios, postes ou lixo NA PAISAGEM. A IA devolve a imagem editada, e só os pixels marcados são
  aproveitados: o resto do arquivo final é o original, byte a byte antes da compressão. Se a IA mexeu no quadro todo, falha.
Só Pillow e numpy: roda no worker de IA, que é a imagem leve.
"""
import io
import os
from pathlib import Path

import numpy as np

FORMATS = {   # tamanho final (px) e proporção pedida à IA
    "square": {"label": "Quadrado 1:1", "size": (1080, 1080), "ratio": "1:1"},
    "portrait": {"label": "Retrato 4:5", "size": (1080, 1350), "ratio": "4:5"},
    "story": {"label": "Story 9:16", "size": (1080, 1920), "ratio": "9:16"},
    "wide": {"label": "Papel de parede 16:9", "size": (2560, 1440), "ratio": "16:9"},
    "poster": {"label": "Pôster 2:3 (impressão)", "size": (2400, 3600), "ratio": "2:3"},
}
STYLES = {
    "deep_blue": {"label": "Azul profundo", "colors": ((6, 9, 24), (24, 44, 92)), "prompt": "deep navy blue abstract atmosphere with soft flowing haze"},
    "aurora": {"label": "Aurora", "colors": ((5, 16, 20), (18, 92, 84)), "prompt": "abstract dark teal and green flowing light curtains, very soft"},
    "sunset": {"label": "Crepúsculo", "colors": ((22, 10, 30), (150, 66, 44)), "prompt": "abstract dusk gradient, deep purple to warm orange near the bottom edge, fine paper grain"},
    "ink": {"label": "Nanquim", "colors": ((8, 8, 10), (52, 52, 58)), "prompt": "abstract black ink wash texture on dark paper, elegant, monochrome"},
    "retro": {"label": "Retrô", "colors": ((16, 20, 40), (176, 92, 60)), "prompt": "retro 1960s space-age travel poster background, flat geometric shapes, muted colors, no planets"},
}
CLEANUP_TARGETS = {"wires": "fios e cabos", "poles": "postes e antenas", "lights": "luzes de lâmpadas", "trash": "objetos soltos e lixo", "people": "pessoas ao fundo"}
_TARGET_EN = {"wires": "wires and cables", "poles": "utility poles and antennas", "lights": "artificial lamps and their glare", "trash": "loose objects and litter", "people": "people in the background"}
MAX_AREA = 0.35
MAX_CHANGE = 16.0        # diferença média (0 a 255) fora da área marcada a partir da qual a edição é recusada
CLEANUP_SIDE = 2048


def background_prompt(style: str, extra: str = "") -> str:
    base = (f"Background artwork only: {STYLES[style]['prompt']}. The center must stay very dark and empty, because a real photograph will be placed "
            "there. Strictly no moon, no planets, no stars pattern, no text, no letters, no logos, no people, no frame.")
    return base + (f" Mood requested by the user (style only, never add objects from it to the center): {extra.strip()[:200]}" if extra.strip() else "")


def cleanup_prompt(targets: list[str]) -> str:
    what = ", ".join(_TARGET_EN[t] for t in targets)
    return (f"Edit the first image. The second image is a mask: white marks the only regions you may change. Inside the white regions remove {what} and "
            "fill with what is naturally behind them, matching texture, noise, light and color. Keep every other pixel, the framing and the size identical. "
            "Do not add stars, moon, planets or any new object.")


def _open(path: Path):
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = 250_000_000
    with Image.open(path) as im:
        return im.convert("RGB")


def _font(size: int, bold: bool = False):
    import reportlab
    from PIL import ImageFont

    return ImageFont.truetype(os.path.join(os.path.dirname(reportlab.__file__), "fonts", "VeraBd.ttf" if bold else "Vera.ttf"), size)


def gradient(size: tuple[int, int], style: str):
    """Degradê vertical com um ruído mínimo (evita faixas) e vinheta."""
    from PIL import Image

    w, h = size
    top, bottom = (np.array(c, np.float32) for c in STYLES[style]["colors"])
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None] ** 1.6
    img = np.broadcast_to(top + (bottom - top) * t, (h, w, 3)).copy()
    img += np.random.default_rng(7).normal(0, 1.2, (h, w, 1)).astype(np.float32)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def cover(im, size: tuple[int, int]):
    from PIL import Image, ImageOps

    return ImageOps.fit(im, size, Image.Resampling.LANCZOS)


def cutout(im) -> tuple:
    """(recorte, máscara) da Lua ou do planeta: o céu preto em volta sai, os mares escuros dentro do disco ficam."""
    from PIL import Image, ImageDraw, ImageFilter

    small = im.convert("L")
    small.thumbnail((800, 800))
    a = np.asarray(small.filter(ImageFilter.GaussianBlur(2)), np.float32)
    lit = a > max(12.0, 0.14 * float(np.percentile(a, 99.5)))
    if not 0.01 < lit.mean() < 0.97:
        return im, None
    # Inunda o céu a partir de uma moldura extra: o que sobra é o disco sem buracos.
    pad = Image.new("L", (small.width + 2, small.height + 2), 0)
    pad.paste(Image.fromarray((lit * 255).astype(np.uint8)), (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    solid = (np.asarray(pad)[1:-1, 1:-1] != 128)
    ys, xs = np.where(solid)
    if not len(ys):
        return im, None
    mask = Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).resize(im.size, Image.Resampling.BICUBIC)
    mask = mask.filter(ImageFilter.GaussianBlur(max(1.0, im.width / 900)))
    k = im.width / small.width
    box = (int(max(xs.min() - 3, 0) * k), int(max(ys.min() - 3, 0) * k), int(min((xs.max() + 4) * k, im.width)), int(min((ys.max() + 4) * k, im.height)))
    return im.crop(box), mask.crop(box)


def _fit_text(draw, text: str, width: int, size: int, bold: bool) -> tuple[list[str], object, int]:
    """Quebra em até 2 linhas e reduz a letra até caber."""
    while True:
        font = _font(size, bold)
        lines, cur = [], ""
        for word in text.split():
            nxt = f"{cur} {word}".strip()
            if draw.textlength(nxt, font=font) <= width or not cur:
                cur = nxt
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
        if (len(lines) <= 2 and all(draw.textlength(x, font=font) <= width for x in lines)) or size <= 14:
            return lines[:3], font, size
        size = int(size * 0.92)


def compose_card(photo: Path, fmt: str, background, title: str, subtitle: str, surface: bool, ai_background: bool):
    """Monta a peça: fundo, a foto REAL por cima, textos e, com IA no fundo, o aviso impresso."""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = FORMATS[fmt]["size"]
    canvas = cover(background, (w, h)).convert("RGB")
    im = _open(photo)
    wide = w > h
    area = (int(w * 0.06), int(h * 0.07), int(w * 0.56), int(h * 0.93)) if wide else (int(w * 0.07), int(h * 0.06), int(w * 0.93), int(h * 0.74))
    aw, ah = area[2] - area[0], area[3] - area[1]
    piece, mask = cutout(im) if surface else (im, None)
    k = min(aw / piece.width, ah / piece.height)
    size = (max(1, round(piece.width * k)), max(1, round(piece.height * k)))
    piece = piece.resize(size, Image.Resampling.LANCZOS)
    x, y = area[0] + (aw - size[0]) // 2, area[1] + (ah - size[1]) // 2
    shade = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(shade)
    grow = int(min(w, h) * 0.02)
    box = (x - grow, y - grow, x + size[0] + grow, y + size[1] + grow)
    d.ellipse(box, fill=200) if mask is not None else d.rectangle(box, fill=170)
    canvas = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), canvas, shade.filter(ImageFilter.GaussianBlur(min(w, h) * 0.035)))
    if mask is not None:
        canvas.paste(piece, (x, y), mask.resize(size, Image.Resampling.LANCZOS))
    else:
        canvas.paste(piece, (x, y))
    draw = ImageDraw.Draw(canvas)
    unit = min(w, h)
    tx, tw = (int(w * 0.61), int(w * 0.34)) if wide else (int(w * 0.07), int(w * 0.86))
    ty = int(h * 0.38) if wide else int(h * 0.78)
    anchor, cx = ("la", tx) if wide else ("ma", w // 2)
    for text, start, bold, color in ((title, int(unit * 0.062), True, (245, 245, 248)), (subtitle, int(unit * 0.028), False, (200, 204, 214))):
        if not text.strip():
            continue
        lines, font, px = _fit_text(draw, text.strip(), tw, start, bold)
        for line in lines:
            draw.text((cx, ty), line, font=font, fill=color, anchor=anchor)
            ty += int(px * 1.3)
        ty += int(unit * 0.012)
    note = "Foto real · fundo gerado por IA" if ai_background else "Feito no SmartCosmos"
    draw.text((w // 2, h - int(unit * 0.03)), note, font=_font(max(12, int(unit * 0.017))), fill=(170, 174, 184), anchor="ms")
    return canvas


# ------------------------------------------------------------------ limpeza da paisagem

def region_mask(size: tuple[int, int], regions: list[dict], feather: float = 0.0):
    from PIL import Image, ImageDraw, ImageFilter

    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for r in regions:
        d.rectangle((r["x"] * size[0], r["y"] * size[1], (r["x"] + r["w"]) * size[0] - 1, (r["y"] + r["h"]) * size[1] - 1), fill=255)
    if feather <= 0:
        return m
    # A transição fica DENTRO da área marcada: nada muda fora dela.
    inner = m.filter(ImageFilter.GaussianBlur(feather))
    a = np.clip((np.asarray(inner, np.float32) - 127.5) * 2, 0, 255) * (np.asarray(m) > 0)
    return Image.fromarray(a.astype(np.uint8))


def cleanup_inputs(photo: Path, regions: list[dict]) -> list[bytes]:
    """[imagem reduzida, máscara PNG do mesmo tamanho]: JPEG novo, sem metadados."""
    from PIL import Image

    im = _open(photo)
    im.thumbnail((CLEANUP_SIDE, CLEANUP_SIDE), Image.Resampling.LANCZOS)
    a, b = io.BytesIO(), io.BytesIO()
    im.save(a, "JPEG", quality=93)
    region_mask(im.size, regions).save(b, "PNG")
    return [a.getvalue(), b.getvalue()]


class EditRejected(RuntimeError):
    pass


def apply_cleanup(photo: Path, edited: bytes, regions: list[dict]) -> tuple[object, dict]:
    """Aproveita da edição só o que foi marcado. Recusa se a IA mudou o resto da cena ou a proporção."""
    from PIL import Image

    im = _open(photo)
    with Image.open(io.BytesIO(edited)) as e:
        ed = e.convert("RGB")
    if abs((ed.width / ed.height) / (im.width / im.height) - 1) > 0.03:
        raise EditRejected("A IA devolveu a imagem com outro enquadramento. Nada foi alterado; tente de novo.")
    small = im.copy()
    small.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    o = np.asarray(small, np.float32)
    n = np.asarray(ed.resize(small.size, Image.Resampling.LANCZOS), np.float32)
    outside = np.asarray(region_mask(small.size, regions)) == 0
    offset = np.median(o[outside] - n[outside], axis=0)   # diferença geral de tom da IA
    change = float(np.abs(o[outside] - n[outside] - offset).mean())
    if change > MAX_CHANGE:
        raise EditRejected("A IA mudou partes que você não marcou, então a edição foi recusada. Marque áreas menores e tente de novo.")
    big = np.asarray(ed.resize(im.size, Image.Resampling.LANCZOS), np.float32) + offset
    big = Image.fromarray(np.clip(big, 0, 255).astype(np.uint8))
    mask = region_mask(im.size, regions, feather=max(1.5, im.width / 700))
    return Image.composite(big, im, mask), {"change_outside": round(change, 2), "area_pct": round(100 * float((~outside).mean()), 1)}


def save_result(im, dest: Path, thumb: Path) -> None:
    """JPG com a marca de imagem editada nos metadados (sem nenhum EXIF da foto original)."""
    from PIL import Image

    exif = Image.Exif()
    exif[0x0131] = "SmartCosmos"                                   # Software
    exif[0x010E] = "Peca criativa do SmartCosmos. Nao e um resultado cientifico."
    im.save(dest, "JPEG", quality=93, exif=exif)
    t = im.copy()
    t.thumbnail((640, 640))
    t.save(thumb, "JPEG", quality=85)
