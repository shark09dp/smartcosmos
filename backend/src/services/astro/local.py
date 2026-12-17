"""Como um evento fica visto de um local: eclipse solar (obscurecimento, horários), eclipse lunar (Lua acima do
horizonte?), chuva de meteoros (altura do radiante, taxa estimada) e planetas (altura no céu escuro)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from . import ephemeris as E
from .night import night_profile


def _iso(dt: datetime, zone: ZoneInfo) -> str:
    return dt.astimezone(zone).isoformat(timespec="minutes")


def _night_of(peak: datetime, zone: ZoneInfo):
    """Noite (meio-dia a meio-dia, hora local) que contém o instante."""
    return (peak.astimezone(zone) - timedelta(hours=12)).date()


def _overlap_fraction(r1: np.ndarray, r2: np.ndarray, d: np.ndarray) -> np.ndarray:
    """Fração da área do disco 1 (Sol) coberta pelo disco 2 (Lua), com centros a distância d (mesma unidade)."""
    out = np.zeros_like(d)
    full = d <= np.abs(r2 - r1)
    out[full] = np.minimum(1.0, (np.minimum(r1, r2)[full] ** 2) / r1[full] ** 2)
    part = (d < r1 + r2) & ~full
    if part.any():
        a, b, c = r1[part], r2[part], d[part]
        alpha = np.arccos(np.clip((c**2 + a**2 - b**2) / (2 * c * a), -1, 1))
        beta = np.arccos(np.clip((c**2 + b**2 - a**2) / (2 * c * b), -1, 1))
        area = a**2 * alpha + b**2 * beta - 0.5 * np.sqrt(np.clip((-c + a + b) * (c + a - b) * (c - a + b) * (c + a + b), 0, None))
        out[part] = area / (np.pi * a**2)
    return out


def solar_eclipse_local(peak: datetime, lat: float, lon: float, elev: float, tz: str) -> dict:
    zone, ts, eph = ZoneInfo(tz), E.ts(), E.eph()
    t_peak = E.utc(peak)
    t = ts.tt_jd(t_peak.tt + np.arange(-240, 241, 1.0) / 1440)
    at = E.observer(lat, lon, elev).at(t)
    sun, moon = at.observe(eph["sun"]).apparent(), at.observe(eph["moon"]).apparent()
    sep = sun.separation_from(moon).radians
    rs = np.arcsin(696000.0 / sun.distance().km)
    rm = np.arcsin(1737.4 / moon.distance().km)
    sun_alt = sun.altaz()[0].degrees
    covered = _overlap_fraction(rs, rm, sep)
    visible = (covered > 0) & (sun_alt > 0)
    if not visible.any():
        return {"visible": False, "message": "Não é visível deste local (a sombra da Lua não passa por aqui ou o Sol está abaixo do horizonte)."}
    i = int(np.where(visible, covered, -1).argmax())
    times = t.utc_datetime()
    idx = np.where(covered > 0)[0]
    magnitude = float((rs[i] + rm[i] - sep[i]) / (2 * rs[i]))
    if sep[i] <= abs(rm[i] - rs[i]):
        local_type = "total" if rm[i] >= rs[i] else "annular"
    else:
        local_type = "partial"
    return {
        "visible": True,
        "local_type": local_type,
        "start": _iso(times[idx[0]], zone),
        "maximum": _iso(times[i], zone),
        "end": _iso(times[idx[-1]], zone),
        "obscuration": round(float(covered[i]), 3),
        "magnitude": round(magnitude, 3),
        "sun_altitude_deg": round(float(sun_alt[i]), 1),
        "warning": "Use filtro solar certificado (ISO 12312-2) na frente da lente e nos olhos durante todas as fases parciais.",
    }


def body_altitude_window(key: str, center: datetime, lat: float, lon: float, elev: float, tz: str, hours: float = 3) -> dict:
    zone, ts = ZoneInfo(tz), E.ts()
    t_c = E.utc(center)
    t = ts.tt_jd(t_c.tt + np.arange(-hours * 60, hours * 60 + 1, 5.0) / 1440)
    alt = E.observer(lat, lon, elev).at(t).observe(E.body(key)).apparent().altaz()[0].degrees
    times = t.utc_datetime()
    i_mid = len(alt) // 2
    up = np.where(alt > 0)[0]
    return {
        "altitude_at_peak_deg": round(float(alt[i_mid]), 1),
        "visible_at_peak": bool(alt[i_mid] > 0),
        "above_horizon_from": _iso(times[up[0]], zone) if len(up) else None,
        "above_horizon_to": _iso(times[up[-1]], zone) if len(up) else None,
    }


def meteor_shower_local(peak: datetime, data: dict, lat: float, lon: float, elev: float, tz: str) -> dict:
    zone = ZoneInfo(tz)
    night = _night_of(peak, zone)
    prof = night_profile(night, lat, lon, elev, tz)
    start, _ = E.night_window(night, tz)
    ts = E.ts()
    t0 = E.utc(start)
    n = len(prof["series"])
    t = ts.tt_jd(t0.tt + np.arange(n) * 10 / 1440)
    radiant = E.star(data["radiant_ra_deg"] / 15, data["radiant_dec_deg"])
    alt = E.observer(lat, lon, elev).at(t).observe(radiant).apparent().altaz()[0].degrees
    sun = np.array([p["sun"] for p in prof["series"]])
    moon = np.array([p["moon"] for p in prof["series"]])
    dark = sun < -18
    score = np.where(dark & (alt > 0), np.sin(np.radians(alt)) * np.where(moon > 0, 0.5, 1.0), 0)
    times = t.utc_datetime()
    if score.max() <= 0:
        return {"visible": False, "night": night.isoformat(),
                "message": "O radiante não sobe acima do horizonte no céu escuro deste local: poucos meteoros (ou nenhum) visíveis."}
    i = int(score.argmax())
    rate = data["zhr"] * float(np.sin(np.radians(alt[i])))
    return {
        "visible": True,
        "night": night.isoformat(),
        "best_time": _iso(times[i], zone),
        "radiant_altitude_deg": round(float(alt[i]), 1),
        "estimated_rate_per_hour": int(round(rate * (0.5 if moon[i] > 0 else 1.0))),
        "moon_illumination": prof["moon"]["illumination"],
        "dark_hours": prof["dark_hours"],
        "tip": "Aponte a câmera a 40-60° do radiante, com lente grande-angular, e deixe o intervalômetro disparando a noite toda.",
    }


def planet_night(peak: datetime, planet: str, lat: float, lon: float, elev: float, tz: str) -> dict:
    """Planetas aparecem já no crepúsculo: considera o céu a partir do fim do crepúsculo civil (Sol a -6°)."""
    zone = ZoneInfo(tz)
    prof = night_profile(_night_of(peak, zone), lat, lon, elev, tz, f"planet:{planet}")
    usable = [p for p in prof["series"] if p["sun"] < -6 and p["target"] > 0]
    best = max(usable, key=lambda p: p["target"]) if usable else None
    t = prof["target"]
    return {
        "night": prof["date"],
        "visible": best is not None,
        "max_altitude_deg": best["target"] if best else None,
        "best_time": best["t"] if best else None,
        "rise": t["rise"], "set": t["set"],
        "sunset": prof["sun"]["sunset"], "sunrise": prof["sun"]["sunrise"],
        **({} if best else {"message": "Fica abaixo do horizonte (ou no claro do dia) durante a noite deste local."}),
    }


def event_local(event: dict, lat: float, lon: float, elev: float, tz: str) -> dict | None:
    kind, data, peak = event["kind"], event["data"], event["peak_at"]
    if kind == "eclipse_solar":
        return solar_eclipse_local(peak, lat, lon, elev, tz)
    if kind == "eclipse_lunar":
        return body_altitude_window("moon", peak, lat, lon, elev, tz)
    if kind == "meteor_shower":
        return meteor_shower_local(peak, data, lat, lon, elev, tz)
    if kind in ("opposition", "elongation", "conjunction"):
        planet = data["planet"] if "planet" in data else data["bodies"][1]
        return planet_night(peak, planet, lat, lon, elev, tz)
    return None
