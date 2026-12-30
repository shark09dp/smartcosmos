"""Leitura de frames para float32 normalizado (0 = preto, 1 = saturação).

Três formas de dado:
- "cfa": mosaico Bayer de uma câmera colorida (RAW ou FITS com BAYERPAT), 2D, com `pattern` ("RGGB", "BGGR"...);
- "mono": câmera monocromática ou FITS sem cor, 2D;
- "rgb": já interpolado (DNG linear de celular, TIFF, JPG/PNG, FITS de 3 planos), (H, W, 3).

O RAW é lido SEM interpolar (dado linear do sensor, só com o nível de preto descontado): a calibração com darks e
flats precisa acontecer antes do debayer.
"""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..frames.formats import ext_of, family
from .exif import read_exif


class UnreadableFrame(ValueError):
    pass


@dataclass
class Frame:
    data: np.ndarray
    kind: str  # cfa | mono | rgb
    pattern: str | None = None
    linear: bool = True
    meta: dict = field(default_factory=dict)

    @property
    def shape(self) -> tuple[int, int]:
        return int(self.data.shape[0]), int(self.data.shape[1])


def _norm_int(arr: np.ndarray) -> np.ndarray:
    top = 255.0 if arr.dtype == np.uint8 else 65535.0
    return arr.astype(np.float32) / top


def _norm_float(arr: np.ndarray) -> np.ndarray:
    arr = np.nan_to_num(arr.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    peak = float(np.max(arr)) if arr.size else 0.0
    if peak > 1.5:
        arr /= 65535.0 if peak <= 65535.0 else peak
    return arr


def _shift_pattern(pattern: str, dx: int, dy: int) -> str:
    grid = [[pattern[0], pattern[1]], [pattern[2], pattern[3]]]
    return "".join(grid[(r + dy) % 2][(c + dx) % 2] for r in (0, 1) for c in (0, 1))


def _read_raw(path: Path) -> Frame:
    import rawpy

    try:
        return _decode_raw(rawpy.imread(str(path)))
    except Exception as exc:  # LibRaw levanta vários tipos, ao abrir ou só ao decodificar (arquivo cortado)
        raise UnreadableFrame(f"RAW ilegível, incompleto ou formato não suportado ({exc.__class__.__name__}). Copie de novo do cartão.") from exc


def _decode_raw(raw) -> Frame:
    import rawpy

    with raw:
        desc = raw.color_desc.decode("ascii", "ignore")
        pat = raw.raw_pattern
        meta = {"white_level": int(raw.white_level)}
        wb = [float(x) for x in (raw.camera_whitebalance or [])]
        if raw.raw_type == rawpy.RawType.Flat and pat is not None and pat.shape == (2, 2) and len(desc) >= 3:
            letters = "".join(desc[int(i)] for i in pat.flatten())
            if set(letters) <= set("RGB") and sorted(letters) == ["B", "G", "G", "R"]:
                img = raw.raw_image_visible.astype(np.float32)
                colors = raw.raw_colors_visible
                black = np.asarray(raw.black_level_per_channel, dtype=np.float32)
                img -= black[colors]
                scale = float(raw.white_level) - float(black.mean())
                img /= max(scale, 1.0)
                np.clip(img, 0.0, None, out=img)
                if len(wb) >= 3 and wb[1] > 0:
                    meta["wb"] = [wb[0] / wb[1], 1.0, wb[2] / wb[1]]
                return Frame(img, "cfa", letters, meta=meta)
        # DNG linear (celular), sensores sem Bayer 2x2 (X-Trans) etc.: o LibRaw interpola, ainda linear.
        rgb = raw.postprocess(gamma=(1, 1), no_auto_bright=True, output_bps=16, use_camera_wb=True, user_flip=0)
    return Frame(rgb.astype(np.float32) / 65535.0, "rgb", meta=meta)


FITS_KEYS = {
    "exposure_s": ("EXPTIME", "EXPOSURE"), "gain": ("GAIN",), "iso": ("ISOSPEED", "ISO"), "temp_c": ("CCD-TEMP", "CCDTEMP", "SET-TEMP"),
    "date_taken": ("DATE-OBS",), "camera": ("INSTRUME",), "image_type": ("IMAGETYP", "FRAME"), "filter": ("FILTER",),
    "focal_mm": ("FOCALLEN",), "pixel_um": ("XPIXSZ",), "telescope": ("TELESCOP",), "object": ("OBJECT",),
    # Centro apontado (dica para o plate solving): graus (Seestar, ASIAIR, N.I.N.A.) ou texto "hh mm ss".
    "ra_deg": ("RA",), "dec_deg": ("DEC",), "ra_str": ("OBJCTRA",), "dec_str": ("OBJCTDEC",),
}


def _read_fits(path: Path) -> Frame:
    from astropy.io import fits

    try:
        with fits.open(str(path), memmap=False) as hdul:
            hdu = next((h for h in hdul if getattr(h, "data", None) is not None and h.data.ndim in (2, 3)), None)
            if hdu is None:
                raise UnreadableFrame("FITS sem imagem.")
            data, header = hdu.data, hdu.header
    except OSError as exc:
        raise UnreadableFrame("FITS ilegível.") from exc
    meta: dict = {}
    for key, names in FITS_KEYS.items():
        for n in names:
            if n in header and header[n] not in (None, ""):
                v = header[n]
                meta[key] = v.strip() if isinstance(v, str) else (float(v) if isinstance(v, (int, float)) else str(v))
                break
    if data.dtype.kind in "iu":
        if data.dtype.itemsize == 1:
            arr = _norm_int(data.astype(np.uint8))
        else:
            arr = np.clip(data.astype(np.float32), 0, None)
            peak = float(arr.max()) if arr.size else 0.0
            arr /= 65535.0 if peak <= 65535.0 else peak
    else:
        arr = _norm_float(data)
    if arr.ndim == 3:
        if arr.shape[0] in (3, 4):
            arr = np.moveaxis(arr[:3], 0, -1)
        return Frame(np.ascontiguousarray(arr[..., :3]), "rgb", meta=meta)
    pattern = str(header.get("BAYERPAT") or header.get("COLORTYP") or "").strip().upper()
    if len(pattern) == 4 and sorted(pattern) == ["B", "G", "G", "R"]:
        # Convenção usada por Siril/N.I.N.A./ASIAIR: o padrão vale para o canto (0,0) depois do deslocamento.
        pattern = _shift_pattern(pattern, int(header.get("XBAYROFF", 0) or 0), int(header.get("YBAYROFF", 0) or 0))
        return Frame(arr, "cfa", pattern, meta=meta)
    return Frame(arr, "mono", meta=meta)


def _read_tiff(path: Path) -> Frame:
    import tifffile

    try:
        arr = tifffile.imread(str(path))
    except Exception as exc:
        raise UnreadableFrame("TIFF ilegível.") from exc
    arr = _norm_int(arr) if arr.dtype.kind in "iu" else _norm_float(arr)
    if arr.ndim == 3 and arr.shape[-1] >= 3:
        return Frame(np.ascontiguousarray(arr[..., :3]), "rgb", linear=False)
    if arr.ndim == 2:
        return Frame(arr, "mono", linear=False)
    raise UnreadableFrame("TIFF com formato de canais não suportado.")


def _read_image(path: Path) -> Frame:
    from PIL import Image

    try:
        with Image.open(path) as im:
            if im.mode in ("I;16", "I;16B", "I"):
                return Frame(np.asarray(im, dtype=np.float32) / 65535.0, "mono", linear=False)
            arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    except Exception as exc:
        raise UnreadableFrame("Imagem ilegível.") from exc
    return Frame(arr, "rgb", linear=False)


def read_frame(path: str | Path) -> Frame:
    path = Path(path)
    fam = family(ext_of(path.name))
    if fam == "raw":
        frame = _read_raw(path)
    elif fam == "fits":
        frame = _read_fits(path)
    elif fam == "tiff":
        frame = _read_tiff(path)
    elif fam == "image":
        frame = _read_image(path)
    elif fam == "video":
        raise UnreadableFrame("Vídeo só entra no método Vídeo ou planeta.")
    else:
        raise UnreadableFrame("Formato não suportado.")
    return frame


def read_metadata(path: str | Path, frame: Frame) -> dict:
    """EXIF (RAW/JPG) ou cabeçalho (FITS), já normalizado para o diagnóstico."""
    out = {k: v for k, v in frame.meta.items() if k in ("exposure_s", "iso", "gain", "temp_c", "date_taken", "camera", "image_type", "filter", "focal_mm", "pixel_um", "telescope", "object", "ra_deg", "dec_deg", "ra_str", "dec_str")}
    if family(ext_of(Path(path).name)) in ("raw", "image", "tiff"):
        for k, v in read_exif(path).items():
            if k in ("exposure_s", "iso", "date_taken", "camera", "focal_mm", "f_number"):
                out.setdefault(k, v)
    h, w = frame.shape
    out.update({"width": w, "height": h, "color": frame.kind, "bayer": frame.pattern, "linear": frame.linear})
    return out


# ------------------------------------------------------------------ formas derivadas

def _plane(data: np.ndarray, pattern: str, color: str) -> list[np.ndarray]:
    h, w = (data.shape[0] // 2) * 2, (data.shape[1] // 2) * 2
    offs = [(0, 0), (0, 1), (1, 0), (1, 1)]
    return [data[r:h:2, c:w:2] for (r, c), p in zip(offs, pattern) if p == color]


def superpixel_rgb(frame: Frame) -> np.ndarray:
    """RGB em meia resolução (cada bloco 2x2 do Bayer vira 1 pixel). Rápido e sem artefato: bom para medir e prever."""
    if frame.kind == "rgb":
        return frame.data
    if frame.kind == "mono":
        return np.repeat(frame.data[..., None], 3, axis=2)
    r = _plane(frame.data, frame.pattern, "R")[0]
    g1, g2 = _plane(frame.data, frame.pattern, "G")
    b = _plane(frame.data, frame.pattern, "B")[0]
    return np.dstack([r, (g1 + g2) * 0.5, b])


def luminance(frame: Frame) -> tuple[np.ndarray, int]:
    """Luminância para medir estrelas e a escala (2 = cada pixel medido vale 2 pixels do sensor)."""
    if frame.kind == "cfa":
        d = frame.data
        h, w = (d.shape[0] // 2) * 2, (d.shape[1] // 2) * 2
        lum = (d[0:h:2, 0:w:2] + d[0:h:2, 1:w:2] + d[1:h:2, 0:w:2] + d[1:h:2, 1:w:2]) * 0.25
        return np.ascontiguousarray(lum, dtype=np.float32), 2
    if frame.kind == "rgb":
        return np.ascontiguousarray(frame.data.mean(axis=2), dtype=np.float32), 1
    return np.ascontiguousarray(frame.data, dtype=np.float32), 1
