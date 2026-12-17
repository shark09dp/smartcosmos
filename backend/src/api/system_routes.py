"""Saúde, metadados públicos (modo de licença, cadastro aberto), créditos/licenças e diagnóstico de filas (admin)."""
import asyncio
from importlib import metadata

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from ..core import license_mode
from ..core.auth import DB, SuperAdmin
from ..core.config import settings

router = APIRouter(tags=["system"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(db: DB):
    await db.execute(text("select 1"))
    return {"status": "ready"}


@router.get("/meta")
async def meta():
    return {
        "name": settings.PROJECT_NAME,
        "license_mode": license_mode.mode(),
        "registration_open": settings.REGISTRATION_OPEN,
        "environment": settings.ENVIRONMENT,
    }


def package_licenses() -> list[dict]:
    out = []
    for dist in metadata.distributions():
        md = dist.metadata
        name = md.get("Name") or ""
        lic = md.get("License-Expression") or ""
        if not lic:
            raw = (md.get("License") or "").strip()
            lic = raw if raw and len(raw) < 80 and "\n" not in raw else ""
        if not lic:
            classifiers = [c.split(" :: ")[-1] for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
            lic = "; ".join(classifiers) or "não informada"
        out.append({"name": name, "version": md.get("Version"), "license": lic})
    return sorted(out, key=lambda x: x["name"].lower())


@router.get("/meta/licenses")
async def licenses():
    """Licenças das bibliotecas Python instaladas (página /creditos)."""
    return {"license_mode": license_mode.mode(), "noncommercial_components": license_mode.NONCOMMERCIAL_COMPONENTS, "python": package_licenses()}


@router.get("/admin/system")
async def system_status(admin: SuperAdmin, db: DB):
    from ..workers.celery_app import celery_app

    db_ok = True
    try:
        await db.execute(text("select 1"))
    except Exception:
        db_ok = False

    def inspect():
        try:
            replies = celery_app.control.inspect(timeout=2).active_queues() or {}
        except Exception:
            return None
        return {worker: sorted(q["name"] for q in queues) for worker, queues in replies.items()}

    workers = await asyncio.to_thread(inspect)
    return {
        "database": db_ok,
        "broker": workers is not None,
        "workers": workers or {},
        "license_mode": license_mode.mode(),
        "environment": settings.ENVIRONMENT,
    }


@router.post("/admin/system/ping-queues")
async def ping_queues(admin: SuperAdmin):
    """Envia uma tarefa `ping` para cada fila. Acompanhe por GET /admin/system/tasks/{id}."""
    from ..workers.tasks import PING_TASKS

    try:
        sent = await asyncio.to_thread(lambda: {q: t.apply_async().id for q, t in PING_TASKS.items()})
    except Exception:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Fila indisponível: o Redis está no ar?")
    return sent


@router.get("/admin/system/tasks/{task_id}")
async def task_status(task_id: str, admin: SuperAdmin):
    from ..workers.celery_app import celery_app

    def read():
        res = celery_app.AsyncResult(task_id)
        return {"id": task_id, "state": res.state, "result": res.result if res.successful() else None}

    return await asyncio.to_thread(read)


@router.get("/admin/system/reference")
async def reference_status(admin: SuperAdmin, db: DB):
    """Dados de referência: cidades do GeoNames carregadas e anos do calendário já calculados."""
    from ..services import geonames
    from ..services.astro import events as gen
    from ..services.astro import store

    return {"geonames_places": await geonames.count(db), "event_years": await store.generated_years(db),
            "events_version": gen.VERSION, "wanted_years": store.wanted_years()}


@router.post("/admin/system/reference/geonames")
async def reference_load_geonames(admin: SuperAdmin, db: DB):
    """Baixa (de novo) as cidades do GeoNames, no worker. Leva 1 a 3 minutos."""
    from ..services import audit
    from ..workers.tasks import load_geonames

    try:
        task = await asyncio.to_thread(load_geonames.delay)
    except Exception:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Fila indisponível: o Redis está no ar?")
    await audit.record(db, "reference.geonames_load", actor_id=admin.id)
    await db.commit()
    return {"task_id": task.id}


@router.post("/admin/system/reference/events/{year}")
async def reference_generate_events(year: int, admin: SuperAdmin, db: DB):
    from ..services import audit
    from ..services.astro import ephemeris
    from ..workers.tasks import generate_events

    try:
        ephemeris.check_year(year)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))
    try:
        task = await asyncio.to_thread(generate_events.delay, year)
    except Exception:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Fila indisponível: o Redis está no ar?")
    await audit.record(db, "reference.events_generate", actor_id=admin.id, target=str(year))
    await db.commit()
    return {"task_id": task.id}
