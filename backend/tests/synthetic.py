"""Campos de estrelas sintéticos para os testes das Fases 3 e 4 (nada de foto real no repositório)."""
import io

import numpy as np


def star_positions(n: int, h: int, w: int, seed: int = 1, margin: int = 20) -> np.ndarray:
    rng = np.random.default_rng(seed)
    xy = np.column_stack([rng.uniform(margin, w - margin, n), rng.uniform(margin, h - margin, n)])
    flux = rng.uniform(0.05, 0.6, n)
    return np.column_stack([xy, flux])


def render(stars: np.ndarray, h: int, w: int, sigma: float = 1.6, elong: float = 1.0, background: float = 0.05,
           noise: float = 0.004, seed: int = 0, dx: float = 0.0, dy: float = 0.0, angle_deg: float = 0.0,
           gradient: float = 0.0) -> np.ndarray:
    """Imagem mono float32: estrelas gaussianas (alongadas em x se elong > 1), fundo, gradiente e ruído.
    (dx, dy, angle_deg): rotação em torno do centro e deslocamento, como um frame com a montagem andando."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.full((h, w), background, np.float32) + gradient * (xx / w)
    cx, cy = w / 2, h / 2
    a = np.deg2rad(angle_deg)
    for x, y, f in stars:
        x2 = cx + (x - cx) * np.cos(a) - (y - cy) * np.sin(a) + dx
        y2 = cy + (x - cx) * np.sin(a) + (y - cy) * np.cos(a) + dy
        x0, x1 = int(max(0, x2 - 12)), int(min(w, x2 + 13))
        y0, y1 = int(max(0, y2 - 12)), int(min(h, y2 + 13))
        if x0 >= x1 or y0 >= y1:
            continue
        sx, sy = sigma * elong, sigma
        img[y0:y1, x0:x1] += f * np.exp(-(((xx[y0:y1, x0:x1] - x2) / sx) ** 2 + ((yy[y0:y1, x0:x1] - y2) / sy) ** 2) / 2)
    img += rng.normal(0, noise, img.shape).astype(np.float32)
    return np.clip(img, 0, 1).astype(np.float32)


def mosaic(rgb: np.ndarray, pattern: str = "RGGB") -> np.ndarray:
    """Imagem RGB -> mosaico Bayer (o que o sensor de uma câmera colorida grava)."""
    h, w, _ = rgb.shape
    out = np.zeros((h, w), np.float32)
    idx = {"R": 0, "G": 1, "B": 2}
    for (r, c), color in zip([(0, 0), (0, 1), (1, 0), (1, 1)], pattern):
        out[r::2, c::2] = rgb[r::2, c::2, idx[color]]
    return out


def fits_bytes(data: np.ndarray, header: dict | None = None) -> bytes:
    from astropy.io import fits

    hdu = fits.PrimaryHDU((np.clip(data, 0, 1) * 65535).astype(np.uint16))
    for k, v in (header or {}).items():
        hdu.header[k] = v
    buf = io.BytesIO()
    hdu.writeto(buf)
    return buf.getvalue()


def tiff_with_exif(iso: int = 800, exposure: tuple[int, int] = (30, 1), make: str = "Canon", model: str = "Canon EOS 600D") -> bytes:
    """TIFF mínimo (little-endian) só com IFD0 (Make, Model, ponteiro EXIF) e o IFD do EXIF, como num CR2/NEF."""
    import struct

    entries0 = []
    data = bytearray()
    base_data = 8 + 2 + 3 * 12 + 4  # cabeçalho + IFD0 com 3 entradas

    def add_ascii(s: str) -> int:
        off = base_data + len(data)
        data.extend(s.encode() + b"\0")
        return off

    mk, md = add_ascii(make), add_ascii(model)
    exif_ifd_off = base_data + len(data)
    entries0 = [(0x010F, 2, len(make) + 1, mk), (0x0110, 2, len(model) + 1, md), (0x8769, 4, 1, exif_ifd_off)]
    exif_entries_n = 3
    rat_off = exif_ifd_off + 2 + exif_entries_n * 12 + 4
    date = b"2026:12:18 22:15:03\0"
    exif = struct.pack("<H", exif_entries_n)
    exif += struct.pack("<HHII", 0x829A, 5, 1, rat_off)
    exif += struct.pack("<HHI", 0x8827, 3, 1) + struct.pack("<HH", iso, 0)
    exif += struct.pack("<HHII", 0x9003, 2, len(date), rat_off + 8)
    exif += struct.pack("<I", 0)
    exif += struct.pack("<II", *exposure) + date
    head = b"II" + struct.pack("<HI", 42, 8)
    ifd0 = struct.pack("<H", 3) + b"".join(struct.pack("<HHII", *e) for e in entries0) + struct.pack("<I", 0)
    return head + ifd0 + bytes(data) + exif
