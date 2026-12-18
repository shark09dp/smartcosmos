"""Construtores curtos das entradas do catálogo. Cada entrada é validada pelo schema do tipo na carga (seed)."""


def _item(kind: str, brand: str, model: str, category: str | None, year: int | None, specs: dict, notes: str | None) -> dict:
    return dict(kind=kind, brand=brand, model=model, category=category, year=year, specs=specs, notes=notes)


def cam(brand, model, category, w, h, rx, ry, year=None, *, cfa: str | None = "RGGB", pixel: float | None = None, notes=None) -> dict:
    specs = dict(sensor_width_mm=w, sensor_height_mm=h, resolution_x=rx, resolution_y=ry, pixel_size_um=pixel, cfa_pattern=cfa)
    return _item("camera", brand, model, category, year, specs, notes)


def lens(brand, model, focal, f_number, *, focal_max=None, mount: str | None = None, year=None, notes=None) -> dict:
    specs = dict(focal_mm=focal, focal_max_mm=focal_max, f_number=f_number)
    return _item("lens", brand, model, mount, year, specs, notes)


def scope(brand, model, aperture, focal, design, *, category: str | None = None, year=None, notes=None) -> dict:
    specs = dict(aperture_mm=aperture, focal_mm=focal, reducer_factor=1.0, design=design)
    return _item("telescope", brand, model, category, year, specs, notes)


def mount(brand, model, type_, payload=None, *, category: str | None = None, year=None, notes=None) -> dict:
    specs = dict(type=type_, guided=False, payload_kg=payload)
    return _item("mount", brand, model, category, year, specs, notes)


def filt(brand, model, type_, *, size=None, bandpass=None, notes=None) -> dict:
    specs = dict(type=type_, size=size, bandpass_nm=bandpass)
    return _item("filter", brand, model, None, None, specs, notes)


def eyepiece(brand, model, focal, afov=None, *, focal_max=None, barrel="1.25", category: str | None = None, notes=None) -> dict:
    specs = dict(focal_mm=focal, focal_max_mm=focal_max, apparent_fov_deg=afov, barrel=barrel)
    return _item("eyepiece", brand, model, category, None, specs, notes)


def accessory(brand, model, type_, *, factor=None, barrel=None, notes=None) -> dict:
    specs = dict(type=type_, factor=factor, barrel=barrel)
    return _item("accessory", brand, model, None, None, specs, notes)


def smart(brand, model, year, *, aperture, focal, sensor: tuple[float, float, int, int, float], design="refractor", notes=None) -> dict:
    """Smart telescope: câmera (sensor l×a mm, resolução, pixel) + ótica + montagem altazimutal GoTo."""
    w, h, rx, ry, pixel = sensor
    specs = dict(
        camera=dict(sensor_width_mm=w, sensor_height_mm=h, resolution_x=rx, resolution_y=ry, pixel_size_um=pixel, cfa_pattern="RGGB"),
        telescope=dict(aperture_mm=aperture, focal_mm=focal, reducer_factor=1.0, design=design),
        mount=dict(type="altaz_goto", guided=False, payload_kg=None),
    )
    return _item("smart_telescope", brand, model, "smart", year, specs, notes)
