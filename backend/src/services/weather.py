"""Previsão de nuvens para a noite (MET Norway, Locationforecast 2.0 "complete"; dados CC BY 4.0, crédito em /creditos).

Termos da MET: User-Agent com identificação (MET_USER_AGENT), no máximo 4 casas nas coordenadas e respeitar o cache
(`Expires`). Aqui: coordenadas com 2 casas (~1 km, também protege a localização exata) e cache no Redis até o `Expires`
(mínimo 10 min, máximo 2 h). A previsão cobre ~9 dias à frente.
"""
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from ..core.config import settings

URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
_redis = None


class WeatherUnavailable(Exception):
    pass


def _cache():
    global _redis
    if _redis is None:
        import redis.asyncio as aioredis

        _redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


async def fetch_forecast(lat: float, lon: float, altitude: int | None) -> dict:
    """JSON bruto da MET (com cache). Separado para os testes trocarem por um falso."""
    lat, lon = round(lat, 2), round(lon, 2)
    key = f"weather:{lat}:{lon}"
    try:
        cached = await _cache().get(key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass  # sem Redis: segue sem cache
    params = {"lat": lat, "lon": lon}
    if altitude is not None:
        params["altitude"] = int(altitude)
    try:
        async with httpx.AsyncClient(timeout=15, headers={"User-Agent": settings.MET_USER_AGENT}) as client:
            r = await client.get(URL, params=params)
    except httpx.HTTPError as e:
        raise WeatherUnavailable("Serviço de previsão fora do ar.") from e
    if r.status_code != 200:
        raise WeatherUnavailable(f"Serviço de previsão respondeu {r.status_code}.")
    data = r.json()
    ttl = 1800
    if "Expires" in r.headers:
        try:
            ttl = int((parsedate_to_datetime(r.headers["Expires"]) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError):
            pass
    try:
        await _cache().set(key, json.dumps(data), ex=max(600, min(ttl, 7200)))
    except Exception:
        pass
    return data


def night_hours(data: dict, start: datetime, end: datetime) -> list[dict]:
    out = []
    for item in data.get("properties", {}).get("timeseries", []):
        t = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))
        if not start <= t <= end:
            continue
        d = item["data"]["instant"]["details"]
        out.append({
            "t": t.isoformat(),
            "cloud": d.get("cloud_area_fraction"),
            "cloud_low": d.get("cloud_area_fraction_low"),
            "cloud_mid": d.get("cloud_area_fraction_medium"),
            "cloud_high": d.get("cloud_area_fraction_high"),
            "fog": d.get("fog_area_fraction"),
            "humidity": d.get("relative_humidity"),
            "temperature": d.get("air_temperature"),
            "dew_point": d.get("dew_point_temperature"),
            "wind": d.get("wind_speed"),
        })
    return out


def assess(hours: list[dict]) -> dict:
    """Resumo simples: nuvens médias, horas com céu limpo (< 20%) e risco de orvalho na lente."""
    if not hours:
        return {"available": False, "message": "Sem previsão para esta data (a previsão cobre só os próximos ~9 dias)."}
    clouds = [h["cloud"] for h in hours if h["cloud"] is not None]
    clear = sum(1 for c in clouds if c < 20)
    dew = any(h["temperature"] is not None and h["dew_point"] is not None and h["temperature"] - h["dew_point"] < 2.5 for h in hours)
    wind = max((h["wind"] or 0) for h in hours)
    avg = sum(clouds) / len(clouds) if clouds else None
    verdict = "limpo" if avg is not None and avg < 20 else ("parcial" if avg is not None and avg < 60 else "encoberto")
    notes = []
    if dew:
        notes.append("Risco de orvalho na lente: leve aquecedor de lente ou aquecedores de mão.")
    if wind >= 8:
        notes.append("Vento forte em algumas horas: tripé baixo, sem a coluna central, e exposições mais curtas.")
    return {"available": True, "verdict": verdict, "average_cloud": round(avg) if avg is not None else None,
            "clear_hours": clear, "max_wind_ms": wind, "dew_risk": dew, "notes": notes}
