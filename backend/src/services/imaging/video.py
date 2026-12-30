"""Leitura de vídeo (SER, AVI, MP4, MOV) quadro a quadro, sem carregar tudo na memória.

SER é o formato das câmeras planetárias (FireCapture, SharpCap): cabeçalho de 178 bytes e quadros crus, 8 a 16 bits,
mono, Bayer ou RGB. O campo de ordem dos bytes é gravado invertido por vários programas; por isso a ordem é decidida pelo
próprio dado (a certa deixa pixels vizinhos parecidos).
"""
import struct
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from ..frames.formats import ext_of
from .io import Frame, UnreadableFrame

SER_HEADER = 178
SER_BAYER = {8: "RGGB", 9: "GRBG", 10: "GBRG", 11: "BGGR"}
MAX_SIDE = 8192


class VideoSource:
    """`n` quadros de `width`x`height`; `frames(indices)` devolve (índice, Frame) na ordem do arquivo."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.fps: float | None = None
        self.linear = False
        self._ser = ext_of(self.path.name) == "ser"
        self._open_ser() if self._ser else self._open_cv()
        if not (0 < self.width <= MAX_SIDE and 0 < self.height <= MAX_SIDE) or self.n < 1:
            raise UnreadableFrame("Vídeo sem quadros legíveis.")

    def _open_ser(self) -> None:
        size = self.path.stat().st_size
        with open(self.path, "rb") as fh:
            head = fh.read(SER_HEADER)
        if len(head) < SER_HEADER or not head.startswith(b"LUCAM"):
            raise UnreadableFrame("SER ilegível.")
        _, color, _, self.width, self.height, self.depth, count = struct.unpack("<7i", head[14:42])
        self.color = color
        self.planes = 3 if color in (100, 101) else 1
        if not (1 <= self.depth <= 16 and 0 < self.width <= MAX_SIDE and 0 < self.height <= MAX_SIDE):
            raise UnreadableFrame("SER com formato não suportado.")
        self.dtype = np.dtype(np.uint8 if self.depth <= 8 else "<u2")
        self.frame_bytes = self.width * self.height * self.planes * self.dtype.itemsize
        self.n = min(max(count, 0), (size - SER_HEADER) // self.frame_bytes)  # gravação interrompida: só o que existe
        self.linear = True
        if self.n and self.dtype.itemsize == 2:
            raw = np.fromfile(self.path, "<u2", self.width * self.height, offset=SER_HEADER).reshape(self.height, self.width)
            step = 2 if color in SER_BAYER else 1

            def rough(a):
                a = a.astype(np.float64)
                return np.abs(a[:, step:] - a[:, :-step]).mean() / max(a.mean(), 1.0)

            if rough(raw.byteswap()) < rough(raw):
                self.dtype = np.dtype(">u2")
        self._time_stamps(size)

    def _time_stamps(self, size: int) -> None:
        """Tempos por quadro no fim do arquivo (opcional): dão a duração e os quadros por segundo."""
        at = SER_HEADER + self.n * self.frame_bytes
        if self.n < 2 or size - at < 8 * self.n:
            return
        t = np.fromfile(self.path, "<i8", self.n, offset=at)
        span = (int(t[-1]) - int(t[0])) / 1e7
        if 0 < span < 86400:
            self.fps = (self.n - 1) / span

    def _open_cv(self) -> None:
        import cv2

        cap = cv2.VideoCapture(str(self.path))
        try:
            if not cap.isOpened():
                raise UnreadableFrame("Vídeo ilegível ou com codec não suportado.")
            self.n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self.width, self.height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
            self.fps = fps if 0 < fps < 2000 else None
        finally:
            cap.release()

    @property
    def duration_s(self) -> float | None:
        return self.n / self.fps if self.fps else None

    def frames(self, indices=None) -> Iterator[tuple[int, Frame]]:
        wanted = range(self.n) if indices is None else sorted({int(i) for i in indices if 0 <= i < self.n})
        yield from self._ser_frames(wanted) if self._ser else self._cv_frames(wanted)

    def _ser_frames(self, wanted) -> Iterator[tuple[int, Frame]]:
        top = float((1 << self.depth) - 1)
        with open(self.path, "rb") as fh:
            for i in wanted:
                fh.seek(SER_HEADER + i * self.frame_bytes)
                a = np.frombuffer(fh.read(self.frame_bytes), self.dtype)
                if a.size * self.dtype.itemsize < self.frame_bytes:
                    return
                a = np.clip(a.astype(np.float32) / top, 0, 1)
                if self.planes == 3:
                    a = a.reshape(self.height, self.width, 3)
                    yield i, Frame(np.ascontiguousarray(a[..., ::-1] if self.color == 101 else a), "rgb")
                elif self.color in SER_BAYER:
                    yield i, Frame(a.reshape(self.height, self.width), "cfa", SER_BAYER[self.color])
                else:
                    yield i, Frame(a.reshape(self.height, self.width), "mono")

    def _cv_frames(self, wanted) -> Iterator[tuple[int, Frame]]:
        """Leitura sequencial (`grab` pula sem decodificar tudo): buscar quadro a quadro erra em vários codecs."""
        import cv2

        targets = iter(wanted)
        nxt = next(targets, None)
        cap = cv2.VideoCapture(str(self.path))
        try:
            i = 0
            while nxt is not None and cap.grab():
                if i == nxt:
                    ok, bgr = cap.retrieve()
                    if ok:
                        yield i, Frame(np.ascontiguousarray(bgr[..., ::-1], np.float32) / 255.0, "rgb", linear=False)
                    nxt = next(targets, None)
                i += 1
        finally:
            cap.release()


def to_rgb_linear(f: Frame) -> np.ndarray:
    """(H, W, C) linear: debayer rápido (bilinear do OpenCV) e curva do vídeo desfeita."""
    import cv2

    from .lunar import to_linear

    if f.kind == "cfa":
        # O OpenCV nomeia o padrão pelo segundo pixel da segunda linha: RGGB é "BayerBG".
        code = {"RGGB": cv2.COLOR_BayerBG2RGB, "GRBG": cv2.COLOR_BayerGB2RGB, "GBRG": cv2.COLOR_BayerGR2RGB, "BGGR": cv2.COLOR_BayerRG2RGB}[f.pattern]
        return cv2.cvtColor((f.data * 65535).astype(np.uint16), code).astype(np.float32) / 65535.0
    data = f.data if f.data.ndim == 3 else f.data[..., None]
    return np.ascontiguousarray(data if f.linear else to_linear(data), np.float32)
