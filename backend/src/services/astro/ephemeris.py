"""Efemérides (skyfield + JPL DE421). Carregadas uma vez por processo.

DE421 cobre 1900-2053. A escala de tempo usa os arquivos embutidos do skyfield (`builtin=True`): nada é baixado além do
.bsp, que já vem na imagem Docker (fora do Docker é baixado do JPL no primeiro uso, ~17 MB).
"""
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from skyfield.api import Loader, Star, wgs84

from ...core.config import settings

MIN_YEAR, MAX_YEAR = 1901, 2052

# Corpos do DE421 pelo nome usado no app.
PLANETS = {
    "mercury": ("mercury", "Mercúrio"),
    "venus": ("venus", "Vênus"),
    "mars": ("mars", "Marte"),
    "jupiter": ("jupiter barycenter", "Júpiter"),
    "saturn": ("saturn barycenter", "Saturno"),
    "uranus": ("uranus barycenter", "Urano"),
    "neptune": ("neptune barycenter", "Netuno"),
}


@lru_cache(maxsize=1)
def _load():
    folder = Path(settings.EPHEMERIS_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    loader = Loader(str(folder), verbose=False)
    return loader.timescale(builtin=True), loader(settings.EPHEMERIS_FILE)


def ts():
    return _load()[0]


def eph():
    return _load()[1]


def body(key: str):
    """Sol, Lua ou planeta pelo nome do app."""
    e = eph()
    if key in ("sun", "moon"):
        return e[key]
    return e[PLANETS[key][0]]


def star(ra_hours: float, dec_deg: float) -> Star:
    return Star(ra_hours=ra_hours, dec_degrees=dec_deg)


def observer(lat: float, lon: float, elevation_m: float = 0):
    return eph()["earth"] + wgs84.latlon(lat, lon, elevation_m=elevation_m)


def topos(lat: float, lon: float, elevation_m: float = 0):
    return wgs84.latlon(lat, lon, elevation_m=elevation_m)


def utc(dt: datetime):
    return ts().from_datetime(dt.astimezone(timezone.utc))


def night_window(night_date: date, tz: str) -> tuple[datetime, datetime]:
    """A "noite de D" vai do meio-dia local de D ao meio-dia local de D+1 (como os planejadores de astrofotografia)."""
    zone = ZoneInfo(tz)
    start = datetime.combine(night_date, time(12, 0), tzinfo=zone)
    return start, start + timedelta(days=1)


def check_year(year: int) -> None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"Ano fora do alcance das efemérides ({MIN_YEAR}-{MAX_YEAR}).")
