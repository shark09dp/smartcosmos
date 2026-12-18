"""Leitor mínimo de EXIF (Python puro) para os RAW baseados em TIFF (CR2, NEF, ARW, DNG, PEF, ORF, RW2...), CR3 (caixas
CMT1/CMT2), RAF (JPEG embutido) e JPEG. O rawpy lê os pixels, mas não expõe ISO, exposição nem data.

Só lê o que o diagnóstico usa: câmera, ISO, exposição, abertura, focal e data da foto.
"""
import struct
from datetime import datetime
from pathlib import Path

HEAD_BYTES = 4 * 1024 * 1024
TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}
TIFF_MAGICS = (42, 0x4F52, 0x5352, 0x55)  # TIFF, ORF ("RO", "RS"), RW2

T_MAKE, T_MODEL, T_EXIF_IFD = 0x010F, 0x0110, 0x8769
T_EXPOSURE, T_FNUMBER, T_ISO, T_DATE_ORIG, T_FOCAL, T_REI = 0x829A, 0x829D, 0x8827, 0x9003, 0x920A, 0x8832


class _Tiff:
    def __init__(self, buf: bytes, base: int):
        self.buf, self.base = buf, base
        order = buf[base:base + 2]
        if order not in (b"II", b"MM"):
            raise ValueError("cabeçalho TIFF inválido")
        self.e = "<" if order == b"II" else ">"
        magic = self._u16(base + 2)
        if magic not in TIFF_MAGICS:
            raise ValueError("TIFF desconhecido")
        self.ifd0 = self._u32(base + 4)

    def _u16(self, off: int) -> int:
        return struct.unpack_from(self.e + "H", self.buf, off)[0]

    def _u32(self, off: int) -> int:
        return struct.unpack_from(self.e + "I", self.buf, off)[0]

    def ifd(self, offset: int) -> dict[int, object]:
        out: dict[int, object] = {}
        pos = self.base + offset
        if pos + 2 > len(self.buf):
            return out
        count = self._u16(pos)
        for i in range(min(count, 512)):
            entry = pos + 2 + i * 12
            if entry + 12 > len(self.buf):
                break
            tag, typ, n = struct.unpack_from(self.e + "HHI", self.buf, entry)
            size = TYPE_SIZES.get(typ, 0) * n
            if size == 0:
                continue
            data_off = entry + 8 if size <= 4 else self.base + self._u32(entry + 8)
            if data_off + size > len(self.buf):
                continue
            try:
                out[tag] = self._value(typ, n, data_off)
            except struct.error:
                continue
        return out

    def _value(self, typ: int, n: int, off: int):
        if typ == 2:
            return self.buf[off:off + n].split(b"\0", 1)[0].decode("ascii", "ignore").strip()
        if typ == 3:
            return struct.unpack_from(self.e + "H", self.buf, off)[0]
        if typ in (4, 9):
            return struct.unpack_from(self.e + ("I" if typ == 4 else "i"), self.buf, off)[0]
        if typ in (5, 10):
            num, den = struct.unpack_from(self.e + ("II" if typ == 5 else "ii"), self.buf, off)
            return num / den if den else None
        return None


def _collect(t: _Tiff, out: dict) -> None:
    ifd0 = t.ifd(t.ifd0)
    for tag, key in ((T_MAKE, "make"), (T_MODEL, "model")):
        if isinstance(ifd0.get(tag), str) and ifd0[tag]:
            out.setdefault(key, ifd0[tag])
    exif_off = ifd0.get(T_EXIF_IFD)
    sub = t.ifd(exif_off) if isinstance(exif_off, int) else {}
    # Alguns arquivos (CR3/CMT2) já são o próprio IFD do EXIF.
    if not sub and T_EXPOSURE in ifd0:
        sub = ifd0
    _from_exif_ifd(sub, out)


def _from_exif_ifd(sub: dict, out: dict) -> None:
    if isinstance(sub.get(T_EXPOSURE), float):
        out.setdefault("exposure_s", round(sub[T_EXPOSURE], 6))
    if isinstance(sub.get(T_FNUMBER), float):
        out.setdefault("f_number", round(sub[T_FNUMBER], 2))
    if isinstance(sub.get(T_FOCAL), float):
        out.setdefault("focal_mm", round(sub[T_FOCAL], 1))
    iso = sub.get(T_ISO) or sub.get(T_REI)
    if isinstance(iso, int) and iso > 0:
        out.setdefault("iso", iso)
    date = sub.get(T_DATE_ORIG)
    if isinstance(date, str):
        try:
            out.setdefault("date_taken", datetime.strptime(date[:19], "%Y:%m:%d %H:%M:%S").isoformat())
        except ValueError:
            pass


def _jpeg_tiff_base(buf: bytes, start: int = 0) -> int | None:
    """Posição do cabeçalho TIFF dentro do bloco APP1 "Exif" de um JPEG."""
    if buf[start:start + 2] != b"\xff\xd8":
        return None
    pos = start + 2
    while pos + 4 < len(buf) and buf[pos] == 0xFF:
        marker, length = buf[pos + 1], struct.unpack_from(">H", buf, pos + 2)[0]
        if marker == 0xE1 and buf[pos + 4:pos + 10] == b"Exif\0\0":
            return pos + 10
        if marker == 0xDA:
            return None
        pos += 2 + length
    return None


def read_exif(path: str | Path) -> dict:
    """EXIF do arquivo ({} quando não há ou o formato não é reconhecido). Nunca lança erro."""
    try:
        with open(path, "rb") as fh:
            buf = fh.read(HEAD_BYTES)
    except OSError:
        return {}
    out: dict = {}
    try:
        if buf[:2] in (b"II", b"MM"):
            _collect(_Tiff(buf, 0), out)
        elif buf[:2] == b"\xff\xd8":
            base = _jpeg_tiff_base(buf)
            if base is not None:
                _collect(_Tiff(buf, base), out)
        elif buf[4:8] == b"ftyp":  # CR3 (ISO BMFF): CMT1 = IFD0, CMT2 = EXIF
            for box in (b"CMT1", b"CMT2"):
                i = buf.find(box)
                if i > 0:
                    _collect(_Tiff(buf, i + 4), out)
        elif buf[:16] == b"FUJIFILMCCD-RAW ":  # RAF: EXIF no JPEG embutido
            jpg = struct.unpack_from(">I", buf, 84)[0]
            base = _jpeg_tiff_base(buf, jpg) if jpg < len(buf) else None
            if base is not None:
                _collect(_Tiff(buf, base), out)
    except (ValueError, struct.error, IndexError):
        pass
    if "make" in out and "model" in out and not out["model"].lower().startswith(out["make"].split()[0].lower()):
        out["camera"] = f"{out['make']} {out['model']}"
    elif "model" in out:
        out["camera"] = out["model"]
    return out
