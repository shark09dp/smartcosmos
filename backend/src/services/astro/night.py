"""Perfil da noite para um local: crepúsculos, Lua, núcleo da Via Láctea e o alvo escolhido.

Tudo em funções puras (sem banco): a API chama em thread (`asyncio.to_thread`), os testes chamam direto.
Horários saem no fuso do local, em ISO 8601 com o deslocamento (ex.: 2027-01-07T20:31-03:00).
"""
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

import numpy as np
from skyfield import almanac

from . import ephemeris as E
from .catalog import TARGETS_BY_KEY

STEP_MIN = 5
DARK_SUN_ALT = -18.0  # noite astronômica
GOOD_ALT = 30.0  # abaixo disso a atmosfera atrapalha muito (extinção, turbulência, poluição do horizonte)
CORE_MIN_ALT = 10.0  # núcleo da Via Láctea já rende foto de paisagem perto do horizonte

PHASE_NAMES = (
    (22.5, "Lua Nova"), (67.5, "Lua Crescente"), (112.5, "Quarto Crescente"), (157.5, "Crescente Gibosa"),
    (202.5, "Lua Cheia"), (247.5, "Minguante Gibosa"), (292.5, "Quarto Minguante"), (337.5, "Lua Minguante"), (360.1, "Lua Nova"),
)

TWILIGHT_EVENING = {3: "sunset", 2: "civil_dusk", 1: "nautical_dusk", 0: "astronomical_dusk"}
TWILIGHT_MORNING = {1: "astronomical_dawn", 2: "nautical_dawn", 3: "civil_dawn", 4: "sunrise"}


@dataclass(frozen=True)
class ResolvedTarget:
    key: str
    name: str
    kind: str
    ra_hours: float | None = None
    dec_deg: float | None = None
    body_key: str | None = None  # planeta ou Lua (posição muda com o tempo)

    def skyfield(self):
        return E.body(self.body_key) if self.body_key else E.star(self.ra_hours, self.dec_deg)


def resolve_target(key: str | None, custom: ResolvedTarget | None = None) -> ResolvedTarget | None:
    """`custom` é o alvo personalizado já carregado do banco (a API confere o dono antes)."""
    if not key:
        return None
    if key.startswith("custom:"):
        if custom is None or custom.key != key:
            raise ValueError("Alvo desconhecido.")
        return custom
    if key == "moon":
        return ResolvedTarget("moon", "Lua", "moon", body_key="moon")
    if key.startswith("planet:") and key[7:] in E.PLANETS:
        p = key[7:]
        return ResolvedTarget(key, E.PLANETS[p][1], "planet", body_key=p)
    t = TARGETS_BY_KEY.get(key)
    if t is None:
        raise ValueError("Alvo desconhecido.")
    return ResolvedTarget(t.key, t.name, t.kind, t.ra_hours, t.dec_deg)


def phase_name(angle_deg: float) -> str:
    return next(name for limit, name in PHASE_NAMES if angle_deg < limit)


def _iso(dt: datetime | None, zone: ZoneInfo) -> str | None:
    return dt.astimezone(zone).isoformat(timespec="minutes") if dt else None


def _intervals(mask: np.ndarray, times: list[datetime], zone: ZoneInfo) -> list[dict]:
    out, start = [], None
    for i, on in enumerate(mask):
        if on and start is None:
            start = i
        if (not on or i == len(mask) - 1) and start is not None:
            end = i if on else i - 1
            minutes = (times[end] - times[start]).total_seconds() / 60
            if minutes >= STEP_MIN:
                out.append({"start": _iso(times[start], zone), "end": _iso(times[end], zone), "hours": round(minutes / 60, 2)})
            start = None
    return out


def _hours(mask: np.ndarray) -> float:
    return round(float(mask.sum()) * STEP_MIN / 60, 2)


def _rise_set(observer, target, t0, t1, zone) -> dict:
    tr, yr = almanac.find_risings(observer, target, t0, t1)
    tset, yset = almanac.find_settings(observer, target, t0, t1)
    rise = next((t.utc_datetime() for t, ok in zip(tr, yr) if ok), None)
    set_ = next((t.utc_datetime() for t, ok in zip(tset, yset) if ok), None)
    return {"rise": _iso(rise, zone), "set": _iso(set_, zone)}


def _track(alt: np.ndarray, dark: np.ndarray, moonless: np.ndarray, times: list[datetime], zone: ZoneInfo, min_alt: float) -> dict:
    """Resumo de um alvo: altura máxima no escuro e horas úteis (acima de `min_alt`)."""
    in_dark = np.where(dark, alt, -90.0)
    i = int(in_dark.argmax())
    best = in_dark[i] > -90
    return {
        "max_alt_dark": round(float(in_dark[i]), 1) if best else None,
        "best_time": _iso(times[i], zone) if best else None,
        "hours_dark": _hours(dark & (alt > min_alt)),
        "hours_moonless": _hours(moonless & (alt > min_alt)),
        "windows": _intervals(moonless & (alt > min_alt), times, zone),
    }


def rate(moonless_hours: float, dark_hours: float, illumination: float) -> str:
    if moonless_hours >= 4:
        return "excelente"
    if moonless_hours >= 2:
        return "boa"
    if moonless_hours >= 1 or (dark_hours >= 2 and illumination < 0.5):
        return "regular"
    return "ruim"


def night_profile(night_date: date, lat: float, lon: float, elevation_m: float, tz: str, target_key: str | None = None,
                  custom: ResolvedTarget | None = None) -> dict:
    E.check_year(night_date.year)
    zone = ZoneInfo(tz)
    ts, eph = E.ts(), E.eph()
    start, end = E.night_window(night_date, tz)
    t0, t1 = E.utc(start), E.utc(end)
    obs = E.observer(lat, lon, elevation_m)
    topos = E.topos(lat, lon, elevation_m)
    target = resolve_target(target_key, custom)

    # Crepúsculos: transições do estado do Sol (4 dia, 3 civil, 2 náutico, 1 astronômico, 0 noite).
    f = almanac.dark_twilight_day(eph, topos)
    tt, states = almanac.find_discrete(t0, t1, f)
    sun_events: dict[str, str | None] = {k: None for k in (*TWILIGHT_EVENING.values(), *TWILIGHT_MORNING.values())}
    prev = int(f(t0))
    for t, s in zip(tt, states):
        s = int(s)
        name = TWILIGHT_EVENING.get(s) if s < prev else TWILIGHT_MORNING.get(s)
        if name and sun_events[name] is None:
            sun_events[name] = _iso(t.utc_datetime(), zone)
        prev = s

    # Série a cada 5 min: altura do Sol, da Lua, do núcleo da Via Láctea e do alvo.
    n = int((end - start).total_seconds() // (STEP_MIN * 60)) + 1
    times_t = ts.tt_jd(t0.tt + np.arange(n) * STEP_MIN / 1440)
    times = [t.astimezone(zone) for t in times_t.utc_datetime()]
    at = obs.at(times_t)
    sun_alt = at.observe(eph["sun"]).apparent().altaz()[0].degrees
    moon_app = at.observe(eph["moon"]).apparent()
    moon_alt = moon_app.altaz()[0].degrees
    core_star = E.star(TARGETS_BY_KEY["milky-way-core"].ra_hours, TARGETS_BY_KEY["milky-way-core"].dec_deg)
    core_alt = at.observe(core_star).apparent().altaz()[0].degrees

    dark = sun_alt < DARK_SUN_ALT
    moonless = dark & (moon_alt < -0.5)

    mid = ts.tt_jd((t0.tt + t1.tt) / 2)
    illum = float(almanac.fraction_illuminated(eph, "moon", mid))
    phase_deg = float(almanac.moon_phase(eph, mid).degrees)

    dark_h, moonless_h = _hours(dark), _hours(moonless)
    out = {
        "date": night_date.isoformat(),
        "timezone": tz,
        "location": {"latitude": lat, "longitude": lon, "elevation_m": elevation_m},
        "sun": sun_events,
        "moon": {
            **_rise_set(obs, eph["moon"], t0, t1, zone),
            "illumination": round(illum, 3),
            "phase_deg": round(phase_deg, 1),
            "phase_name": phase_name(phase_deg),
        },
        "dark_hours": dark_h,
        "moonless_dark_hours": moonless_h,
        "dark_windows": _intervals(dark, times, zone),
        "moonless_windows": _intervals(moonless, times, zone),
        "milky_way_core": {**_track(core_alt, dark, moonless, times, zone, CORE_MIN_ALT), **_rise_set(obs, core_star, t0, t1, zone)},
        "target": None,
        "rating": rate(moonless_h, dark_h, illum),
    }

    target_alt = None
    if target:
        tgt = target.skyfield()
        app = at.observe(tgt).apparent()
        target_alt = app.altaz()[0].degrees
        i_mid = n // 2
        moon_sep = float(moon_app[i_mid].separation_from(app[i_mid]).degrees)
        out["target"] = {
            "key": target.key, "name": target.name, "kind": target.kind,
            "ra_hours": target.ra_hours, "dec_deg": target.dec_deg,
            "moon_separation_deg": round(moon_sep, 1),
            **_track(target_alt, dark, moonless, times, zone, GOOD_ALT),
            **_rise_set(obs, tgt, t0, t1, zone),
        }
        if target.body_key:  # planeta/Lua: declinação da noite (para a NPF completa)
            ra, dec, _ = app[i_mid].radec()
            out["target"]["ra_hours"], out["target"]["dec_deg"] = round(ra.hours, 4), round(dec.degrees, 3)

    out["series"] = [
        {"t": _iso(times[i], zone), "sun": round(float(sun_alt[i]), 1), "moon": round(float(moon_alt[i]), 1),
         "core": round(float(core_alt[i]), 1), **({"target": round(float(target_alt[i]), 1)} if target_alt is not None else {})}
        for i in range(0, n, 2)  # a cada 10 min para o gráfico
    ]
    out["summary"] = summarize(out)
    return out


def _hm(iso: str | None) -> str:
    return iso[11:16] if iso else "—"


def _n(x: float) -> str:
    """Número com vírgula decimal (pt-BR)."""
    return f"{x:.1f}".replace(".", ",")


def summarize(p: dict) -> list[str]:
    """Frases curtas, em português simples, sobre a noite (base para a ficha de campo e, depois, para o Copiloto)."""
    lines = []
    moon = p["moon"]
    pct = round(moon["illumination"] * 100)
    if p["dark_hours"] == 0:
        lines.append("Não há noite astronômica nesta data e local: o céu não fica totalmente escuro.")
    else:
        lines.append(f"Céu totalmente escuro das {_hm(p['sun']['astronomical_dusk'])} às {_hm(p['sun']['astronomical_dawn'])} "
                     f"({_n(p['dark_hours'])} h).")
    if pct <= 5:
        lines.append(f"{moon['phase_name']} ({pct}% iluminada): ótima noite para o céu profundo.")
    elif p["moonless_dark_hours"] > 0:
        w = p["moonless_windows"]
        lines.append(f"{moon['phase_name']} ({pct}% iluminada). Sem Lua no céu escuro por {_n(p['moonless_dark_hours'])} h"
                     + (f", das {_hm(w[0]['start'])} às {_hm(w[-1]['end'])}." if w else "."))
    else:
        lines.append(f"{moon['phase_name']} ({pct}% iluminada) no céu a noite toda: prefira Lua, planetas ou alvos brilhantes com filtro.")
    core = p["milky_way_core"]
    if core["hours_moonless"] > 0:
        lines.append(f"Núcleo da Via Láctea fotografável por {_n(core['hours_moonless'])} h sem Lua; melhor por volta das {_hm(core['best_time'])}.")
    elif core["hours_dark"] > 0:
        lines.append("O núcleo da Via Láctea aparece no escuro, mas junto com a Lua: contraste reduzido.")
    t = p.get("target")
    if t:
        if t["hours_moonless"] > 0:
            lines.append(f"{t['name']}: {_n(t['hours_moonless'])} h acima de 30° no escuro sem Lua; ponto mais alto às {_hm(t['best_time'])} "
                         f"({t['max_alt_dark']:.0f}°).")
        elif t["hours_dark"] > 0:
            lines.append(f"{t['name']}: fica acima de 30° no escuro, mas com a Lua no céu (a {t['moon_separation_deg']:.0f}° dela).")
        elif t["max_alt_dark"] is not None and t["max_alt_dark"] > 0:
            lines.append(f"{t['name']}: no máximo {t['max_alt_dark']:.0f}° de altura no escuro, baixo demais para boas fotos.")
        else:
            lines.append(f"{t['name']} não sobe no céu escuro nesta noite e local.")
    return lines


def rank_targets(night_date: date, lat: float, lon: float, elevation_m: float, tz: str, targets) -> list[dict]:
    """Catálogo ordenado pelas horas úteis (acima de 30°, escuro, sem Lua). Sol e Lua calculados uma vez só."""
    E.check_year(night_date.year)
    zone = ZoneInfo(tz)
    ts, eph = E.ts(), E.eph()
    start, end = E.night_window(night_date, tz)
    t0 = E.utc(start)
    n = int((end - start).total_seconds() // (STEP_MIN * 60)) + 1
    times_t = ts.tt_jd(t0.tt + np.arange(n) * STEP_MIN / 1440)
    times = [t.astimezone(zone) for t in times_t.utc_datetime()]
    at = E.observer(lat, lon, elevation_m).at(times_t)
    dark = at.observe(eph["sun"]).apparent().altaz()[0].degrees < DARK_SUN_ALT
    moonless = dark & (at.observe(eph["moon"]).apparent().altaz()[0].degrees < -0.5)
    out = []
    for t in targets:
        alt = at.observe(E.star(t.ra_hours, t.dec_deg)).apparent().altaz()[0].degrees
        tr = _track(alt, dark, moonless, times, zone, GOOD_ALT)
        out.append({"key": t.key, "name": t.name, "kind": t.kind, "difficulty": getattr(t, "difficulty", "personalizado"), "max_alt_dark": tr["max_alt_dark"],
                    "best_time": tr["best_time"], "hours_moonless": tr["hours_moonless"], "hours_dark": tr["hours_dark"]})
    return sorted(out, key=lambda x: (-x["hours_moonless"], -x["hours_dark"], -(x["max_alt_dark"] or -90)))
