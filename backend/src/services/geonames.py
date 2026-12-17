"""Cidades do GeoNames (cities1000: todas com 1.000+ habitantes; CC BY 4.0, crédito em /creditos).

Carga única (worker, ~150 mil linhas): baixa o zip e a lista de estados (admin1), grava em `geo_places`. A busca é
local: o nome digitado nunca sai do servidor. O fuso horário de um ponto qualquer vem da cidade mais próxima.
"""
import csv
import io
import unicodedata
import zipfile

import httpx
from sqlalchemy import delete, func, insert, select, text

from ..core.config import settings
from ..models.sky import GeoPlace

BATCH = 5000


def ascii_fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


def parse_admin1(content: str) -> dict[str, str]:
    out = {}
    for line in content.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            out[parts[0]] = parts[1]
    return out


def parse_cities(lines, admin1: dict[str, str]):
    """Linhas do cities1000.txt (TSV, 19 colunas) -> dicts de GeoPlace."""
    for row in csv.reader(lines, delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(row) < 19 or not row[17]:
            continue
        elev = row[15] or row[16]
        try:
            elevation = int(elev) if elev and int(elev) > -500 else None
        except ValueError:
            elevation = None
        yield {
            "geoname_id": int(row[0]), "name": row[1][:200], "ascii_name": (row[2] or ascii_fold(row[1]))[:200],
            "country_code": row[8][:2], "admin1": admin1.get(f"{row[8]}.{row[10]}"),
            "latitude": float(row[4]), "longitude": float(row[5]), "elevation_m": elevation,
            "population": int(row[14] or 0), "timezone": row[17][:40],
        }


async def download() -> tuple[bytes, str]:
    async with httpx.AsyncClient(timeout=120, follow_redirects=True, headers={"User-Agent": settings.MET_USER_AGENT}) as client:
        cities = await client.get(f"{settings.GEONAMES_BASE_URL}/cities1000.zip")
        cities.raise_for_status()
        admin = await client.get(f"{settings.GEONAMES_BASE_URL}/admin1CodesASCII.txt")
        admin.raise_for_status()
    return cities.content, admin.text


async def load(db, zip_bytes: bytes, admin1_text: str) -> int:
    admin1 = parse_admin1(admin1_text)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        with z.open("cities1000.txt") as f:
            lines = io.TextIOWrapper(f, encoding="utf-8")
            await db.execute(delete(GeoPlace))
            batch, total = [], 0
            for row in parse_cities(lines, admin1):
                batch.append(row)
                if len(batch) >= BATCH:
                    await db.execute(insert(GeoPlace), batch)
                    total += len(batch)
                    batch = []
            if batch:
                await db.execute(insert(GeoPlace), batch)
                total += len(batch)
    return total


async def count(db) -> int:
    return await db.scalar(select(func.count()).select_from(GeoPlace)) or 0


async def search(db, q: str, limit: int = 10) -> list[GeoPlace]:
    folded = ascii_fold(q)
    if len(folded) < 2:
        return []
    like = folded.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    stmt = (select(GeoPlace).where(func.lower(GeoPlace.ascii_name).like(like, escape="\\"))
            .order_by(GeoPlace.population.desc()).limit(limit))
    return list((await db.execute(stmt)).scalars().all())


async def nearest(db, lat: float, lon: float) -> GeoPlace | None:
    """Cidade mais próxima (para sugerir o fuso). Janela de ±3° e distância aproximada (equiretangular)."""
    stmt = (
        select(GeoPlace)
        .where(GeoPlace.latitude.between(lat - 3, lat + 3), GeoPlace.longitude.between(lon - 3, lon + 3))
        .order_by(text("power(latitude - :lat, 2) + power((longitude - :lon) * cos(radians(:lat)), 2)"))
        .params(lat=lat, lon=lon)
        .limit(1)
    )
    return await db.scalar(stmt)
