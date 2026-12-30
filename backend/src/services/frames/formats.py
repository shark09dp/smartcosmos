"""Formatos aceitos no upload (sem dependência científica: a API usa só esta lista)."""

RAW_EXTS = ("cr2", "cr3", "crw", "nef", "nrw", "arw", "srf", "sr2", "dng", "raf", "orf", "rw2", "pef", "srw", "3fr", "iiq", "erf", "kdc", "mrw", "x3f")
FITS_EXTS = ("fits", "fit", "fts")
TIFF_EXTS = ("tif", "tiff")
IMAGE_EXTS = ("jpg", "jpeg", "png")
VIDEO_EXTS = ("ser", "avi", "mp4", "mov")

SUPPORTED_EXTS = (*RAW_EXTS, *FITS_EXTS, *TIFF_EXTS, *IMAGE_EXTS, *VIDEO_EXTS)


def family(ext: str) -> str | None:
    ext = ext.lower()
    if ext in RAW_EXTS:
        return "raw"
    if ext in FITS_EXTS:
        return "fits"
    if ext in TIFF_EXTS:
        return "tiff"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    return None


def ext_of(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
