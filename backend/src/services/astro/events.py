"""Gera os eventos astronômicos de um ano (calendário global). Tudo calculado com as efemérides do JPL (DE421),
exceto os parâmetros das chuvas de meteoros (IMO, com crédito).

Eclipses solares: calculados aqui pela geometria Sol-Lua-Terra (gama = menor distância do eixo da sombra ao centro da
Terra, em raios terrestres; cone da umbra decide total × anular). Conferido com o catálogo da NASA/Espenak para
2026-2030 (datas, horários e gama). Eclipses lunares: `skyfield.eclipselib`.

Saída: dicionários prontos para `astro_events` (horários em UTC). `code` é estável: a carga faz upsert por ele.
"""
from datetime import datetime, timezone

import numpy as np
from skyfield import almanac, eclipselib
from skyfield.framelib import ecliptic_J2000_frame
from skyfield.positionlib import Geocentric
from skyfield.api import wgs84
from skyfield.searchlib import find_maxima, find_minima

from . import ephemeris as E
from .catalog import SHOWERS

# Mudou o cálculo? Suba a versão: os anos já gerados são refeitos sozinhos (tarefa ensure_reference_data).
VERSION = 1

R_EARTH, R_SUN, R_MOON = 6378.137, 696000.0, 1737.4
SUPERMOON_KM = 361_900  # Lua cheia a menos disso do centro da Terra (≈ 90% do caminho até o perigeu)
CONJ_PLANETS = ("mercury", "venus", "mars", "jupiter", "saturn")
MOON_CONJ_PLANETS = ("venus", "mars", "jupiter", "saturn")
CONJ_MAX_DEG, MOON_CONJ_MAX_DEG, MIN_ELONGATION = 2.0, 2.0, 15.0

PHASES = {
    0: ("new", "Lua Nova", "Noite mais escura do mês: a melhor para Via Láctea e céu profundo."),
    1: ("first_quarter", "Quarto Crescente", "A Lua se põe por volta da meia-noite: a segunda metade da noite fica escura."),
    2: ("full", "Lua Cheia", "Lua no céu a noite toda. Boa noite para fotografar a própria Lua e paisagens iluminadas."),
    3: ("last_quarter", "Quarto Minguante", "A Lua nasce por volta da meia-noite: a primeira metade da noite fica escura."),
}
SEASONS = {
    0: ("Equinócio de março", "Início do outono no hemisfério sul (primavera no norte)."),
    1: ("Solstício de junho", "Início do inverno no hemisfério sul: as noites mais longas do ano."),
    2: ("Equinócio de setembro", "Início da primavera no hemisfério sul (outono no norte)."),
    3: ("Solstício de dezembro", "Início do verão no hemisfério sul: as noites mais curtas do ano."),
}
LUNAR_PT = {"Penumbral": ("penumbral", "Eclipse lunar penumbral"), "Partial": ("partial", "Eclipse lunar parcial"),
            "Total": ("total", "Eclipse lunar total")}
SOLAR_PT = {"total": "Eclipse solar total", "annular": "Eclipse solar anular", "hybrid": "Eclipse solar híbrido",
            "partial": "Eclipse solar parcial"}


def _dt(t) -> datetime:
    return t.utc_datetime().replace(microsecond=0)


def _event(code, kind, title, summary, peak, importance=1, starts=None, ends=None, source="calculated", **data) -> dict:
    return {"code": code, "kind": kind, "title": title, "summary": summary, "peak_at": peak, "starts_at": starts,
            "ends_at": ends, "importance": importance, "source": source, "year": peak.year, "data": data}


def _range(year: int):
    ts = E.ts()
    return ts.utc(year, 1, 1), ts.utc(year + 1, 1, 1)


def moon_phase_events(year: int) -> list[dict]:
    eph, (t0, t1) = E.eph(), _range(year)
    tt, yy = almanac.find_discrete(t0, t1, almanac.moon_phases(eph))
    out = []
    for t, y in zip(tt, yy):
        key, title, summary = PHASES[int(y)]
        peak = _dt(t)
        dist = float(eph["earth"].at(t).observe(eph["moon"]).distance().km)
        importance, extra = (2 if key == "new" else 1), {}
        if key == "full" and dist < SUPERMOON_KM:
            title, importance = "Superlua (Lua Cheia)", 2
            summary = "Lua cheia perto do ponto mais próximo da Terra: até 14% maior que na Lua cheia mais distante."
            extra["supermoon"] = True
        out.append(_event(f"moon:{key}:{peak:%Y-%m-%d}", "moon_phase", title, summary, peak, importance,
                          phase=key, distance_km=round(dist), **extra))
    return out


def season_events(year: int) -> list[dict]:
    eph, (t0, t1) = E.eph(), _range(year)
    tt, yy = almanac.find_discrete(t0, t1, almanac.seasons(eph))
    return [_event(f"season:{int(y)}:{year}", "season", SEASONS[int(y)][0], SEASONS[int(y)][1], _dt(t)) for t, y in zip(tt, yy)]


def _magnitude(key: str, t) -> float | None:
    try:
        from skyfield.magnitudelib import planetary_magnitude

        return round(float(planetary_magnitude(E.eph()["earth"].at(t).observe(E.body(key)))), 1)
    except Exception:  # nem todo planeta tem fórmula no skyfield
        return None


def opposition_events(year: int) -> list[dict]:
    eph, (t0, t1) = E.eph(), _range(year)
    out = []
    for key in ("mars", "jupiter", "saturn", "uranus", "neptune"):
        tt, yy = almanac.find_discrete(t0, t1, almanac.oppositions_conjunctions(eph, E.body(key)))
        for t, y in zip(tt, yy):
            if int(y) != 1:
                continue
            name = E.PLANETS[key][1]
            dist = float(eph["earth"].at(t).observe(E.body(key)).distance().au)
            major = key in ("mars", "jupiter", "saturn")
            out.append(_event(
                f"opposition:{key}:{year}", "opposition", f"Oposição de {name}",
                f"{name} fica do lado oposto ao Sol: nasce ao anoitecer, passa a noite toda no céu e está no brilho máximo do ano."
                + ("" if major else " Precisa de telescópio ou teleobjetiva para aparecer como disco."),
                _dt(t), 3 if major else 1, planet=key, distance_au=round(dist, 3), magnitude=_magnitude(key, t),
            ))
    return out


def _elongation(key: str):
    eph = E.eph()
    earth, sun, planet = eph["earth"], eph["sun"], E.body(key)

    def f(t):
        e = earth.at(t)
        return e.observe(planet).apparent().separation_from(e.observe(sun).apparent()).degrees

    f.step_days = 5
    return f


def elongation_events(year: int) -> list[dict]:
    eph, (t0, t1) = E.eph(), _range(year)
    out = []
    for key in ("mercury", "venus"):
        tt, vals = find_maxima(t0, t1, _elongation(key))
        name = E.PLANETS[key][1]
        for t, v in zip(tt, vals):
            e = eph["earth"].at(t)
            lon_p = e.observe(E.body(key)).apparent().frame_latlon(ecliptic_J2000_frame)[1].degrees
            lon_s = e.observe(eph["sun"]).apparent().frame_latlon(ecliptic_J2000_frame)[1].degrees
            evening = ((lon_p - lon_s + 540) % 360 - 180) > 0
            when = "ao anoitecer, no oeste" if evening else "antes do amanhecer, no leste"
            peak = _dt(t)
            out.append(_event(
                f"elongation:{key}:{peak:%Y-%m-%d}", "elongation",
                f"{name} no maior afastamento do Sol ({'noite' if evening else 'manhã'})",
                f"Melhor época para ver {name} {when}: {round(float(v))}° do Sol.", peak, 2,
                planet=key, elongation_deg=round(float(v), 1), evening=bool(evening),
            ))
    return out


def _separation(a_key: str, b_key: str):
    eph = E.eph()
    earth, a, b = eph["earth"], E.body(a_key), E.body(b_key)

    def f(t):
        e = earth.at(t)
        return e.observe(a).apparent().separation_from(e.observe(b).apparent()).degrees

    f.step_days = 0.25 if "moon" in (a_key, b_key) else 1.0
    return f


def _sun_elongation(key: str, t) -> float:
    e = E.eph()["earth"].at(t)
    return float(e.observe(E.body(key)).apparent().separation_from(e.observe(E.eph()["sun"]).apparent()).degrees)


def conjunction_events(year: int) -> list[dict]:
    t0, t1 = _range(year)
    out = []
    pairs = [(a, b) for i, a in enumerate(CONJ_PLANETS) for b in CONJ_PLANETS[i + 1:]]
    pairs += [("moon", p) for p in MOON_CONJ_PLANETS]
    for a, b in pairs:
        limit = MOON_CONJ_MAX_DEG if a == "moon" else CONJ_MAX_DEG
        tt, seps = find_minima(t0, t1, _separation(a, b))
        for t, sep in zip(tt, seps):
            sep = float(sep)
            if sep > limit:
                continue
            planet = b
            if _sun_elongation(planet, t) < MIN_ELONGATION or (a != "moon" and _sun_elongation(a, t) < MIN_ELONGATION):
                continue  # perto demais do Sol para ver
            na = "Lua" if a == "moon" else E.PLANETS[a][1]
            nb = E.PLANETS[b][1]
            peak = _dt(t)
            close = "muito próximos" if sep < 1 else "próximos"
            sep_txt = f"{sep:.1f}".replace(".", ",")
            if a == "moon":
                title, summary = f"Lua perto de {nb}", f"A Lua passa a {sep_txt}° de {nb}: ótima composição com lente de 50 a 200 mm."
            else:
                title, summary = f"Conjunção {na}–{nb}", f"{na} e {nb} ficam {close} no céu ({sep_txt}° de distância)."
            importance = 2 if sep < 1 or {a, b} == {"venus", "jupiter"} else 1
            out.append(_event(f"conjunction:{a}-{b}:{peak:%Y-%m-%d}", "conjunction", title, summary, peak, importance, bodies=[a, b], separation_deg=round(sep, 2)))
    return out


def solar_eclipse_events(year: int) -> list[dict]:
    ts, eph, (t0, t1) = E.ts(), E.eph(), _range(year)
    earth, sun, moon = eph["earth"], eph["sun"], eph["moon"]
    tt, yy = almanac.find_discrete(t0, t1, almanac.moon_phases(eph))
    out = []
    for tn in tt[yy == 0]:
        minutes = np.arange(-360, 361, 1.0)
        t = ts.tt_jd(tn.tt + minutes / 1440)
        e = earth.at(t)
        S, M = e.observe(sun).position.km, e.observe(moon).position.km
        D = M - S
        L = np.linalg.norm(D, axis=0)
        d = D / L
        s = -(M * d).sum(axis=0)
        closest = M + s * d
        dist = np.linalg.norm(closest, axis=0)
        i = int(dist.argmin())
        gamma = float(dist[i] / R_EARTH)
        fu, fp = np.arcsin((R_SUN - R_MOON) / L[i]), np.arcsin((R_SUN + R_MOON) / L[i])
        ru, rp = R_MOON - s[i] * np.tan(fu), R_MOON + s[i] * np.tan(fp)
        if dist[i] > R_EARTH + rp:
            continue
        if dist[i] < R_EARTH + abs(ru):
            ru_surface = R_MOON - (s[i] - R_EARTH * np.sqrt(max(0.0, 1 - gamma * gamma))) * np.tan(fu)
            kind = "total" if ru > 0 else ("hybrid" if ru_surface > 0 else "annular")
        else:
            kind = "partial"
        # Ponto de máximo: onde o eixo da sombra passa mais perto da Terra (para os parciais, perto de um dos polos).
        greatest = Geocentric(closest[:, i] / dist[i] * R_EARTH / 149_597_870.7, t=t[i])
        lat, lon = wgs84.latlon_of(greatest)
        peak = _dt(t[i])
        out.append(_event(
            f"eclipse:solar:{peak:%Y-%m-%d}", "eclipse_solar", SOLAR_PT[kind],
            "NUNCA olhe ou fotografe o Sol sem filtro solar certificado (ISO 12312-2) na frente da lente. "
            "Veja no detalhe do evento se ele é visível do seu local.",
            peak, 3, eclipse_type=kind, gamma=round(gamma, 4),
            greatest_lat=round(lat.degrees, 1), greatest_lon=round(lon.degrees, 1),
        ))
    return out


AU_KM = 149_597_870.7


def _latlon(pos_km: np.ndarray, t) -> tuple[float, float]:
    lat, lon = wgs84.latlon_of(Geocentric(pos_km / AU_KM, t=t))
    return round(float(lat.degrees), 3), round(float(lon.degrees), 3)


def solar_eclipse_path(peak: datetime, step_min: float = 1.0) -> dict:
    """Faixa da sombra (umbra/antumbra) na superfície, minuto a minuto, em torno do pico.

    Linha central: onde o eixo Sol-Lua fura a Terra. Limites norte e sul: retas paralelas ao eixo, deslocadas pelo
    raio da sombra na superfície, na direção perpendicular ao movimento da sombra. Aproximação esférica (sem o
    achatamento da Terra nem o relevo): erro de alguns km a dezenas de km nas bordas, bom para mapa e para saber se
    a faixa passa perto, não para escolher a rua. Eclipse parcial não tem faixa (o eixo não toca a Terra).
    """
    ts, eph = E.ts(), E.eph()
    earth, sun, moon = eph["earth"], eph["sun"], eph["moon"]
    t_peak = ts.from_datetime(peak)
    minutes = np.arange(-240, 240 + step_min, step_min)
    t = ts.tt_jd(t_peak.tt + minutes / 1440)
    e = earth.at(t)
    S, M = e.observe(sun).position.km, e.observe(moon).position.km
    D = M - S
    L = np.linalg.norm(D, axis=0)
    d = D / L
    md = (M * d).sum(axis=0)
    closest = M - md * d
    fu = np.arcsin((R_SUN - R_MOON) / L)
    # Direção do movimento da sombra no plano fundamental (derivada do ponto mais próximo) e a normal a ela.
    vel = np.gradient(closest, axis=1)
    vel -= (vel * d).sum(axis=0) * d
    vel /= np.maximum(np.linalg.norm(vel, axis=0), 1e-9)
    normal = np.cross(d.T, vel.T).T  # aponta para um dos lados da faixa
    central, north, south, widths = [], [], [], []
    for k in range(len(minutes)):
        mm = M[:, k]
        disc = md[k] ** 2 - (mm @ mm) + R_EARTH ** 2
        if disc <= 0:
            continue
        s_hit = -md[k] - np.sqrt(disc)  # primeira intersecção, do lado voltado para a Lua
        radius = abs(R_MOON - s_hit * np.tan(fu[k]))  # raio da umbra (ou antumbra) na distância da superfície
        lat, lon = _latlon(mm + s_hit * d[:, k], t[k])
        when = _dt(t[k]).isoformat()
        central.append([lat, lon, when])
        sides = []
        for sign in (1, -1):
            base = mm + sign * radius * normal[:, k]
            bd = base @ d[:, k]
            disc2 = bd ** 2 - (base @ base) + R_EARTH ** 2
            if disc2 <= 0:
                sides.append(None)
                continue
            sides.append(_latlon(base + (-bd - np.sqrt(disc2)) * d[:, k], t[k]))
        # Rotula pelo lado de maior latitude média.
        a, b = sides
        if a is not None and b is not None and a[0] < b[0]:
            a, b = b, a
        if a is not None:
            north.append(list(a))
        if b is not None:
            south.append(list(b))
        # Largura na superfície: o raio projetado cresce com a inclinação do eixo em relação ao chão.
        hit = mm + s_hit * d[:, k]
        cos_z = abs(float(hit @ d[:, k]) / R_EARTH)
        widths.append((float(np.linalg.norm(closest[:, k])), 2 * radius / max(cos_z, 0.05)))
    return {
        "central": central, "north": north, "south": south,
        # Largura no ponto de máximo (eixo mais perto do centro da Terra); nas pontas, a sombra rasante alarga muito.
        "width_km": round(min(widths)[1]) if widths else None,
        "starts_at": central[0][2] if central else None, "ends_at": central[-1][2] if central else None,
    }


def lunar_eclipse_events(year: int) -> list[dict]:
    eph, (t0, t1) = E.eph(), _range(year)
    tt, yy, details = eclipselib.lunar_eclipses(t0, t1, eph)
    out = []
    for i, (t, y) in enumerate(zip(tt, yy)):
        key, title = LUNAR_PT[eclipselib.LUNAR_ECLIPSES[int(y)]]
        peak = _dt(t)
        umbral = float(details["umbral_magnitude"][i])
        penumbral = float(details["penumbral_magnitude"][i])
        summary = {
            "total": "A Lua fica avermelhada (\"Lua de sangue\"). Seguro de ver e fotografar sem filtro.",
            "partial": "Parte da Lua escurece na sombra da Terra. Seguro de ver e fotografar sem filtro.",
            "penumbral": "Escurecimento sutil, difícil de perceber a olho nu; aparece em fotos comparadas.",
        }[key]
        out.append(_event(f"eclipse:lunar:{peak:%Y-%m-%d}", "eclipse_lunar", title, summary, peak,
                          3 if key != "penumbral" else 2, eclipse_type=key,
                          umbral_magnitude=round(umbral, 3), penumbral_magnitude=round(penumbral, 3)))
    return out


def solar_longitude(t) -> np.ndarray:
    e = E.eph()["earth"].at(t)
    return e.observe(E.eph()["sun"]).apparent().frame_latlon(ecliptic_J2000_frame)[1].degrees


def time_of_solar_longitude(year: int, target: float):
    """Instante (no ano) em que λ☉ (J2000) = target. Chute pela data do equinócio e 3 passos de Newton."""
    ts = E.ts()
    t = ts.utc(year, 3, 20.5 + (target % 360) / 0.98565)
    for _ in range(4):
        diff = (target - float(solar_longitude(t)) + 540) % 360 - 180
        t = ts.tt_jd(t.tt + diff / 0.98565)
    return t


def meteor_shower_events(year: int) -> list[dict]:
    eph = E.eph()
    out = []
    for sh in SHOWERS:
        t = time_of_solar_longitude(year, sh.peak_solar_longitude)
        peak = _dt(t)
        if peak.year != year:  # λ☉ perto da virada do ano pode cair no ano vizinho
            t = time_of_solar_longitude(year + (1 if peak.year < year else -1), sh.peak_solar_longitude)
            peak = _dt(t)
            if peak.year != year:
                continue
        start_year = year - 1 if sh.start[0] > peak.month else year
        end_year = year + 1 if sh.end[0] < peak.month else year
        starts = datetime(start_year, *sh.start, tzinfo=timezone.utc)
        ends = datetime(end_year, *sh.end, 23, 59, tzinfo=timezone.utc)
        illum = float(almanac.fraction_illuminated(eph, "moon", t))
        moon = "pouca Lua" if illum < 0.3 else ("Lua média" if illum < 0.7 else "Lua forte")
        importance = (3 if illum < 0.5 else 2) if sh.major else 1
        hemisphere = "melhor do hemisfério sul" if sh.dec_deg < -15 else ("melhor do hemisfério norte" if sh.dec_deg > 30 else "visível dos dois hemisférios")
        out.append(_event(
            f"shower:{sh.code}:{year}", "meteor_shower", f"Chuva de meteoros {sh.name}",
            f"Pico com taxa ideal (ZHR) de cerca de {sh.zhr} meteoros por hora; {moon} ({round(illum * 100)}%). "
            f"Radiante {hemisphere}. Na prática se vê bem menos que o ZHR: depende do céu e da altura do radiante.",
            peak, importance, starts=starts, ends=ends, source="imo",
            imo_code=sh.code, zhr=sh.zhr, velocity_kms=sh.velocity_kms, radiant_ra_deg=sh.ra_deg, radiant_dec_deg=sh.dec_deg,
            parent=sh.parent, solar_longitude=sh.peak_solar_longitude, moon_illumination=round(illum, 3),
        ))
    return out


def generate_year(year: int) -> list[dict]:
    E.check_year(year)
    events = []
    for fn in (moon_phase_events, season_events, opposition_events, elongation_events, conjunction_events,
               solar_eclipse_events, lunar_eclipse_events, meteor_shower_events):
        events.extend(fn(year))
    seen, unique = set(), []
    for ev in sorted(events, key=lambda e: e["peak_at"]):
        if ev["code"] not in seen:
            seen.add(ev["code"])
            unique.append(ev)
    return unique

