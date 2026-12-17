"""Grava os eventos de um ano em `astro_events` (upsert por `code`) e controla quais anos já estão prontos."""
import asyncio
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from ...models.sky import AstroEvent
from ..ai.router import get_setting, set_setting
from . import events as gen

SETTING = "events_years"  # {"2027": versão do gerador}


async def generated_years(db) -> dict[str, int]:
    return dict(await get_setting(db, SETTING, {}))


async def is_ready(db, year: int) -> bool:
    return (await generated_years(db)).get(str(year)) == gen.VERSION


async def store_year(db, year: int) -> int:
    """Calcula (em thread: CPU) e grava. Idempotente; códigos que sumiram do cálculo são apagados (sessões ficam sem o
    vínculo pelo ON DELETE SET NULL)."""
    rows = await asyncio.to_thread(gen.generate_year, year)
    codes = [r["code"] for r in rows]
    for r in rows:
        stmt = insert(AstroEvent).values(**r)
        stmt = stmt.on_conflict_do_update(
            index_elements=[AstroEvent.code],
            set_={k: stmt.excluded[k] for k in r if k != "code"},
        )
        await db.execute(stmt)
    await db.execute(delete(AstroEvent).where(AstroEvent.year == year, AstroEvent.code.not_in(codes)))
    years = await generated_years(db)
    years[str(year)] = gen.VERSION
    await set_setting(db, SETTING, years)
    return len(rows)


def wanted_years(now: datetime | None = None) -> list[int]:
    """Ano atual e o próximo (a partir de outubro, o calendário já mostra janeiro seguinte)."""
    y = (now or datetime.now(timezone.utc)).year
    return [y, y + 1]


async def events_between(db, start: datetime, end: datetime, kinds: list[str] | None, min_importance: int = 1):
    stmt = select(AstroEvent).where(AstroEvent.peak_at >= start, AstroEvent.peak_at < end, AstroEvent.importance >= min_importance)
    if kinds:
        stmt = stmt.where(AstroEvent.kind.in_(kinds))
    return list((await db.execute(stmt.order_by(AstroEvent.peak_at))).scalars().all())
