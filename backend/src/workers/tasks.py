"""Tarefas Celery. Executores síncronos que abrem o próprio motor assíncrono (NullPool) por tarefa."""
import asyncio
import socket
import time

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from ..core.config import settings
from ..services import quota_service
from .celery_app import celery_app


def _ping(queue: str) -> dict:
    return {"queue": queue, "worker": socket.gethostname(), "at": time.time()}


@celery_app.task(name="src.workers.tasks.ping_light")
def ping_light() -> dict:
    return _ping("light")


@celery_app.task(name="src.workers.tasks.ping_heavy")
def ping_heavy() -> dict:
    return _ping("heavy")


@celery_app.task(name="src.workers.tasks.ping_ai")
def ping_ai() -> dict:
    return _ping("ai")


async def _expire() -> int:
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as db:
            n = await quota_service.expire_reservations(db)
            await db.commit()
            return n
    finally:
        await engine.dispose()


@celery_app.task(name="src.workers.tasks.expire_quota_reservations")
def expire_quota_reservations() -> int:
    """Hora em hora (beat): apaga reservas de cota vencidas (upload abandonado no meio)."""
    return asyncio.run(_expire())


async def _with_db(fn):
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            result = await fn(db)
            await db.commit()
            return result
    finally:
        await engine.dispose()


@celery_app.task(name="src.workers.tasks.generate_events")
def generate_events(year: int) -> int:
    """Calcula e grava os eventos astronômicos de um ano (idempotente, ~3 s)."""
    from ..services.astro import store

    return asyncio.run(_with_db(lambda db: store.store_year(db, int(year))))


@celery_app.task(name="src.workers.tasks.load_geonames", time_limit=900)
def load_geonames() -> int:
    """Baixa e carrega as cidades do GeoNames (~150 mil). Refaz a tabela inteira."""
    from ..services import geonames

    async def run(db):
        zip_bytes, admin1 = await geonames.download()
        return await geonames.load(db, zip_bytes, admin1)

    return asyncio.run(_with_db(run))


@celery_app.task(name="src.workers.tasks.ensure_reference_data")
def ensure_reference_data() -> dict:
    """Ao subir o worker e todo dia 1º: eventos do ano atual e do próximo (ou de versão antiga do cálculo) e, se a
    tabela estiver vazia, as cidades. Só enfileira o que falta."""
    from ..services import geonames
    from ..services.astro import store

    async def check(db):
        missing = [y for y in store.wanted_years() if not await store.is_ready(db, y)]
        return missing, await geonames.count(db)

    missing, places = asyncio.run(_with_db(check))
    for y in missing:
        generate_events.delay(y)
    if places == 0:
        load_geonames.delay()
    return {"event_years_queued": missing, "geonames_queued": places == 0}


PING_TASKS = {"light": ping_light, "heavy": ping_heavy, "ai": ping_ai}
