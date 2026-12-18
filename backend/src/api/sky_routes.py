"""Fase 2: locais, cidades, alvos, perfil da noite, previsão do tempo, calendário de eventos e sessões planejadas.

Cálculos astronômicos rodam em thread (`asyncio.to_thread`): são CPU, mas curtos (< 1 s). A geração de um ano de
eventos (~3 s) vai para a fila leve do worker.
"""
import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select, update

from ..core.auth import DB, CurrentUser
from ..models.equipment import EquipmentProfile, EquipmentRig
from ..models.plan import Plan
from ..models.sky import AstroEvent, CustomTarget, ImagingSession, Location
from ..schemas.equipment import CameraSpecs, MountSpecs
from ..schemas.sky import (
    CustomTargetIn, CustomTargetOut, EventOut, GeoPlaceOut, LocationIn, LocationOut, NightIn, SessionIn, SessionOut, SessionUpdate,
)
from ..services import custom_targets, field_sheet, geonames, planner, weather
from ..services.astro import ephemeris as E
from ..services.astro import events as events_calc
from ..services.astro import local as local_calc
from ..services.astro import night as night_calc
from ..services.astro import store
from ..services.astro.catalog import TARGETS
from .equipment_routes import rig_values

router = APIRouter(tags=["sky"])

MAX_LOCATIONS = 50
MAX_CUSTOM_TARGETS = 200
EVENT_KINDS = ("moon_phase", "season", "opposition", "elongation", "conjunction", "eclipse_solar", "eclipse_lunar", "meteor_shower")


# ---------------------------------------------------------------- locais e cidades

async def _own_location(db, user, location_id: uuid.UUID) -> Location:
    loc = await db.get(Location, location_id)
    if loc is None or loc.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Local não encontrado.")
    return loc


async def _clear_default(db, user, keep: uuid.UUID | None = None) -> None:
    stmt = update(Location).where(Location.user_id == user.id, Location.is_default.is_(True))
    if keep:
        stmt = stmt.where(Location.id != keep)
    await db.execute(stmt.values(is_default=False))


@router.get("/locations", response_model=list[LocationOut])
async def list_locations(user: CurrentUser, db: DB):
    q = select(Location).where(Location.user_id == user.id).order_by(Location.is_default.desc(), Location.name)
    return (await db.execute(q)).scalars().all()


@router.post("/locations", response_model=LocationOut, status_code=status.HTTP_201_CREATED)
async def create_location(data: LocationIn, user: CurrentUser, db: DB):
    n = await db.scalar(select(func.count()).select_from(Location).where(Location.user_id == user.id))
    if n >= MAX_LOCATIONS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Limite de {MAX_LOCATIONS} locais. Apague algum que não usa mais.")
    loc = Location(user_id=user.id, **data.model_dump())
    loc.name = loc.name.strip()
    if n == 0:
        loc.is_default = True  # o primeiro local vira o padrão
    if loc.is_default:
        await _clear_default(db, user)
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return loc


@router.put("/locations/{location_id}", response_model=LocationOut)
async def update_location(location_id: uuid.UUID, data: LocationIn, user: CurrentUser, db: DB):
    loc = await _own_location(db, user, location_id)
    for k, v in data.model_dump().items():
        setattr(loc, k, v)
    loc.name = loc.name.strip()
    if loc.is_default:
        await _clear_default(db, user, keep=loc.id)
    await db.commit()
    await db.refresh(loc)
    return loc


@router.delete("/locations/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(location_id: uuid.UUID, user: CurrentUser, db: DB):
    loc = await _own_location(db, user, location_id)
    await db.delete(loc)
    await db.commit()


@router.get("/geo/search", response_model=list[GeoPlaceOut])
async def geo_search(user: CurrentUser, db: DB, q: Annotated[str, Query(min_length=2, max_length=80)]):
    return await geonames.search(db, q)


@router.get("/geo/status")
async def geo_status(user: CurrentUser, db: DB):
    return {"places": await geonames.count(db)}


@router.get("/geo/nearest", response_model=GeoPlaceOut | None)
async def geo_nearest(user: CurrentUser, db: DB, lat: Annotated[float, Query(ge=-90, le=90)], lon: Annotated[float, Query(ge=-180, le=180)]):
    return await geonames.nearest(db, lat, lon)


# ---------------------------------------------------------------- alvos e perfil da noite

@router.get("/targets")
async def list_targets(user: CurrentUser, db: DB):
    stars = [{"key": t.key, "name": t.name, "designation": t.designation, "kind": t.kind, "ra_hours": t.ra_hours,
              "dec_deg": t.dec_deg, "magnitude": t.magnitude, "size_arcmin": t.size_arcmin, "difficulty": t.difficulty,
              "focal_min_mm": t.focal_min_mm, "focal_max_mm": t.focal_max_mm, "tip": t.tip} for t in TARGETS]
    moving = [{"key": "moon", "name": "Lua", "designation": "Lua", "kind": "moon", "difficulty": "iniciante",
               "focal_min_mm": 200, "focal_max_mm": 2000, "tip": "Melhor perto do quarto crescente ou minguante: as crateras ganham relevo."}]
    moving += [{"key": f"planet:{k}", "name": name, "designation": name, "kind": "planet", "difficulty": "intermediario",
                "focal_min_mm": 1000, "focal_max_mm": 6000, "tip": "Grave vídeo com focal longa e empilhe os melhores quadros."}
               for k, (_, name) in E.PLANETS.items() if k not in ("uranus", "neptune")]
    custom = [{"key": custom_targets.key_of(t), "name": t.name, "designation": "Alvo personalizado", "kind": t.kind,
               "ra_hours": t.ra_hours, "dec_deg": t.dec_deg, "magnitude": t.magnitude, "size_arcmin": t.size_arcmin,
               "difficulty": "personalizado", "custom": True, "tip": t.notes or ""}
              for t in await custom_targets.list_for(db, user.id)]
    return custom + stars + moving


@router.get("/custom-targets", response_model=list[CustomTargetOut])
async def list_custom_targets(user: CurrentUser, db: DB):
    return await custom_targets.list_for(db, user.id)


async def _own_custom(db, user, target_id: uuid.UUID) -> CustomTarget:
    t = await db.get(CustomTarget, target_id)
    if t is None or t.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alvo não encontrado.")
    return t


@router.post("/custom-targets", response_model=CustomTargetOut, status_code=status.HTTP_201_CREATED)
async def create_custom_target(data: CustomTargetIn, user: CurrentUser, db: DB):
    count = await db.scalar(select(func.count()).select_from(CustomTarget).where(CustomTarget.user_id == user.id))
    if count >= MAX_CUSTOM_TARGETS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Limite de {MAX_CUSTOM_TARGETS} alvos personalizados.")
    t = CustomTarget(user_id=user.id, **{**data.model_dump(), "name": data.name.strip()})
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return t


@router.put("/custom-targets/{target_id}", response_model=CustomTargetOut)
async def update_custom_target(target_id: uuid.UUID, data: CustomTargetIn, user: CurrentUser, db: DB):
    t = await _own_custom(db, user, target_id)
    for k, v in data.model_dump().items():
        setattr(t, k, v.strip() if k == "name" else v)
    await db.commit()
    await db.refresh(t)
    return t


@router.delete("/custom-targets/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_custom_target(target_id: uuid.UUID, user: CurrentUser, db: DB):
    """Sessões que usavam o alvo guardam o retrato do plano; ao recalcular, avisam que o alvo sumiu."""
    t = await _own_custom(db, user, target_id)
    await db.delete(t)
    await db.commit()


async def _where(db, user, data: NightIn) -> dict:
    if data.location_id:
        loc = await _own_location(db, user, data.location_id)
        return {"name": loc.name, "latitude": loc.latitude, "longitude": loc.longitude, "elevation_m": loc.elevation_m,
                "timezone": loc.timezone, "bortle": loc.bortle, "id": str(loc.id)}
    return {"name": "Coordenadas", "latitude": data.latitude, "longitude": data.longitude, "elevation_m": data.elevation_m,
            "timezone": data.timezone, "bortle": None, "id": None}


async def rig_info(db, user, rig_id: uuid.UUID) -> dict:
    values = await rig_values(db, user, rig_id)
    rig = await db.get(EquipmentRig, rig_id)
    cam = await db.get(EquipmentProfile, rig.camera_id)
    optic = await db.get(EquipmentProfile, rig.optic_id)
    mount = await db.get(EquipmentProfile, rig.mount_id) if rig.mount_id else None
    return {
        **values, "id": str(rig.id), "name": rig.name, "camera": cam.name, "optic": optic.name,
        "mount": mount.name if mount else None,
        "mount_type": MountSpecs.model_validate(mount.specs).type if mount else "fixed_tripod",
        "best_iso": CameraSpecs.model_validate(cam.specs).best_iso,
    }


async def _max_lights(db, user) -> int | None:
    return await db.scalar(select(Plan.max_lights_per_stack).where(Plan.id == user.plan_id))


def _profile(night: date, where: dict, target_key: str | None, custom=None) -> dict:
    try:
        return night_calc.night_profile(night, where["latitude"], where["longitude"], where["elevation_m"], where["timezone"],
                                        target_key, custom)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))


@router.post("/planner/night")
async def planner_night(data: NightIn, user: CurrentUser, db: DB):
    """Perfil completo da noite (com a série para o gráfico) e, com kit, as recomendações de captura."""
    where = await _where(db, user, data)
    rig = await rig_info(db, user, data.rig_id) if data.rig_id else None
    custom = await custom_targets.resolve(db, user.id, data.target_key)
    profile = await asyncio.to_thread(_profile, data.date, where, data.target_key, custom)
    return {"location": where, "rig": rig, "profile": profile,
            "recommendation": planner.recommend(profile, rig, await _max_lights(db, user))}


def _rank_targets(night: date, where: dict, extra=()) -> list[dict]:
    return night_calc.rank_targets(night, where["latitude"], where["longitude"], where["elevation_m"], where["timezone"],
                                   [*extra, *TARGETS])


@router.get("/planner/targets")
async def planner_targets(user: CurrentUser, db: DB, location_id: uuid.UUID, night: date = Query(alias="date")):
    """Alvos do catálogo ordenados pelas horas úteis (acima de 30°, no escuro, sem Lua) nesta noite e local."""
    where = await _where(db, user, NightIn(date=night, location_id=location_id))
    try:
        E.check_year(night.year)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))
    extra = [custom_targets.to_resolved(t) for t in await custom_targets.list_for(db, user.id)]
    return await asyncio.to_thread(_rank_targets, night, where, extra)


@router.get("/weather")
async def night_weather(user: CurrentUser, db: DB, location_id: uuid.UUID, night: date = Query(alias="date")):
    loc = await _own_location(db, user, location_id)
    start, end = E.night_window(night, loc.timezone)
    try:
        data = await weather.fetch_forecast(loc.latitude, loc.longitude, loc.elevation_m)
    except weather.WeatherUnavailable as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Previsão do tempo indisponível agora: {e}")
    hours = weather.night_hours(data, start.astimezone(timezone.utc), end.astimezone(timezone.utc))
    return {"hours": hours, "assessment": weather.assess(hours), "source": "MET Norway"}


# ---------------------------------------------------------------- calendário

def _request_year(year: int) -> None:
    """Enfileira a geração do ano (sem duplicar: a tarefa é idempotente e a trava evita enxurrada)."""
    from ..workers.tasks import generate_events

    try:
        generate_events.apply_async(args=[year], task_id=f"events-{year}-{int(datetime.now().timestamp()) // 300}")
    except Exception:
        pass  # sem fila no ar: o calendário mostra "gerando" e tenta de novo na próxima visita


@router.get("/events")
async def list_events(
    user: CurrentUser, db: DB,
    year: Annotated[int, Query(ge=E.MIN_YEAR, le=E.MAX_YEAR)],
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
    kinds: Annotated[list[str] | None, Query()] = None,
    min_importance: Annotated[int, Query(ge=1, le=3)] = 1,
):
    """Eventos do ano (ou do mês). Ano ainda não calculado: `generating: true` e a geração entra na fila."""
    if kinds and any(k not in EVENT_KINDS for k in kinds):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tipo de evento desconhecido.")
    if not await store.is_ready(db, year):
        await asyncio.to_thread(_request_year, year)
        return {"generating": True, "items": []}
    if month:
        start = datetime(year, month, 1, tzinfo=timezone.utc) - timedelta(days=1)  # margem de fuso
        end = (datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=timezone.utc)) + timedelta(days=1)
    else:
        start, end = datetime(year, 1, 1, tzinfo=timezone.utc), datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    items = await store.events_between(db, start, end, kinds, min_importance)
    return {"generating": False, "items": [EventOut.model_validate(e).model_dump(mode="json") for e in items]}


@router.get("/events/upcoming", response_model=list[EventOut])
async def upcoming_events(user: CurrentUser, db: DB, limit: Annotated[int, Query(ge=1, le=30)] = 6,
                          min_importance: Annotated[int, Query(ge=1, le=3)] = 2):
    now = datetime.now(timezone.utc)
    for y in (now.year, now.year + 1):
        if not await store.is_ready(db, y):
            await asyncio.to_thread(_request_year, y)
    q = (select(AstroEvent).where(AstroEvent.peak_at >= now - timedelta(hours=12), AstroEvent.importance >= min_importance)
         .order_by(AstroEvent.peak_at).limit(limit))
    return (await db.execute(q)).scalars().all()


async def _event(db, event_id: uuid.UUID) -> AstroEvent:
    ev = await db.get(AstroEvent, event_id)
    if ev is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evento não encontrado.")
    return ev


@router.get("/events/{event_id}", response_model=EventOut)
async def get_event(event_id: uuid.UUID, user: CurrentUser, db: DB):
    return await _event(db, event_id)


@router.get("/events/{event_id}/path")
async def eclipse_path(event_id: uuid.UUID, user: CurrentUser, db: DB):
    """Faixa da totalidade (ou do anel) de um eclipse solar, para o mapa. Parcial não tem faixa: devolve vazia."""
    ev = await _event(db, event_id)
    if ev.kind != "eclipse_solar":
        raise HTTPException(status.HTTP_409_CONFLICT, "Só eclipses solares têm faixa de totalidade.")
    kind = (ev.data or {}).get("eclipse_type")
    if kind == "partial":
        return {"eclipse_type": kind, "central": [], "north": [], "south": [], "width_km": None, "starts_at": None, "ends_at": None}
    path = await asyncio.to_thread(events_calc.solar_eclipse_path, ev.peak_at)
    return {"eclipse_type": kind, **path}


@router.get("/events/{event_id}/local")
async def event_local(event_id: uuid.UUID, location_id: uuid.UUID, user: CurrentUser, db: DB):
    """Como o evento fica visto de um dos seus locais (eclipse, radiante da chuva de meteoros, altura do planeta)."""
    ev = await _event(db, event_id)
    loc = await _own_location(db, user, location_id)
    payload = {"kind": ev.kind, "data": ev.data, "peak_at": ev.peak_at}
    result = await asyncio.to_thread(local_calc.event_local, payload, loc.latitude, loc.longitude, loc.elevation_m, loc.timezone)
    return {"location": {"id": str(loc.id), "name": loc.name, "timezone": loc.timezone}, "local": result}


# ---------------------------------------------------------------- sessões

async def _own_session(db, user, session_id: uuid.UUID) -> ImagingSession:
    s = await db.get(ImagingSession, session_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada.")
    return s


async def _compute_plan(db, user, night: date, location_id: uuid.UUID, rig_id: uuid.UUID | None, target_key: str | None) -> dict:
    where = await _where(db, user, NightIn(date=night, location_id=location_id))
    rig = await rig_info(db, user, rig_id) if rig_id else None
    custom = await custom_targets.resolve(db, user.id, target_key)
    profile = await asyncio.to_thread(_profile, night, where, target_key, custom)
    profile.pop("series", None)  # o gráfico é recalculado ao abrir; o retrato guarda só o resumo
    rec = planner.recommend(profile, rig, await _max_lights(db, user))
    return {"location": where, "rig": rig, "night": profile, "recommendation": rec,
            "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(user: CurrentUser, db: DB, status_: Annotated[str | None, Query(alias="status")] = None):
    q = select(ImagingSession).where(ImagingSession.user_id == user.id)
    if status_:
        q = q.where(ImagingSession.status == status_)
    return (await db.execute(q.order_by(ImagingSession.night_date.desc()))).scalars().all()


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(data: SessionIn, user: CurrentUser, db: DB):
    if data.event_id:
        await _event(db, data.event_id)
    if data.target_key and data.target_key.startswith(custom_targets.PREFIX) and await custom_targets.load(db, user.id, data.target_key) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Alvo desconhecido.")
    if data.location_id is None:
        # Sessão só para processar fotos: guarda o kit (o diagnóstico usa), sem perfil da noite nem checklist.
        rig = await rig_info(db, user, data.rig_id) if data.rig_id else None
        plan, checklist = {"rig": rig, "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, []
    else:
        plan = await _compute_plan(db, user, data.night_date, data.location_id, data.rig_id, data.target_key)
        rig = plan["rig"]
        checklist = planner.checklist(plan["recommendation"]["mode"], bool(rig and rig["tracking"]))
    s = ImagingSession(
        user_id=user.id, title=data.title.strip(), night_date=data.night_date, location_id=data.location_id,
        rig_id=data.rig_id, event_id=data.event_id, target_key=data.target_key, notes=data.notes, plan=plan,
        checklist=checklist,
    )
    db.add(s)
    await db.commit()
    await db.refresh(s)
    return s


@router.get("/sessions/{session_id}", response_model=SessionOut)
async def get_session(session_id: uuid.UUID, user: CurrentUser, db: DB):
    return await _own_session(db, user, session_id)


@router.put("/sessions/{session_id}", response_model=SessionOut)
async def update_session(session_id: uuid.UUID, data: SessionUpdate, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    changes = data.model_dump(exclude_unset=True)
    if "checklist" in changes:
        changes["checklist"] = [i.model_dump() for i in data.checklist or []]
    for k, v in changes.items():
        setattr(s, k, v.strip() if k == "title" and v else v)
    await db.commit()
    await db.refresh(s)
    return s


@router.post("/sessions/{session_id}/recalculate", response_model=SessionOut)
async def recalculate_session(session_id: uuid.UUID, user: CurrentUser, db: DB):
    """Refaz o plano com o local e o kit atuais (ex.: depois de trocar a lente do kit)."""
    s = await _own_session(db, user, session_id)
    if s.location_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "O local desta sessão foi apagado: escolha outro local antes de recalcular.")
    s.plan = await _compute_plan(db, user, s.night_date, s.location_id, s.rig_id, s.target_key)
    await db.commit()
    await db.refresh(s)
    return s


@router.get("/sessions/{session_id}/night")
async def session_night(session_id: uuid.UUID, user: CurrentUser, db: DB):
    """Perfil completo (com série do gráfico) a partir do retrato salvo: funciona mesmo se o local foi apagado."""
    s = await _own_session(db, user, session_id)
    where = s.plan.get("location")
    if not where:
        raise HTTPException(status.HTTP_409_CONFLICT, "Sessão sem local.")
    custom = await custom_targets.resolve(db, user.id, s.target_key)
    return await asyncio.to_thread(_profile, s.night_date, where, s.target_key, custom)


@router.get("/sessions/{session_id}/field-sheet.pdf")
async def session_field_sheet(session_id: uuid.UUID, user: CurrentUser, db: DB):
    """Ficha de campo em PDF A4 (ReportLab), a partir do retrato salvo do plano."""
    s = await _own_session(db, user, session_id)
    where = (s.plan or {}).get("location")
    if not where or not (s.plan or {}).get("night"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta sessão não tem plano da noite: a ficha de campo não se aplica.")
    custom = await custom_targets.resolve(db, user.id, s.target_key)
    try:
        night = await asyncio.to_thread(night_calc.night_profile, s.night_date, where["latitude"], where["longitude"],
                                        where["elevation_m"], where["timezone"], s.target_key, custom)
    except ValueError:
        night = None  # alvo apagado: a ficha sai sem o gráfico
    pdf = await asyncio.to_thread(field_sheet.build, s.title, s.night_date, s.plan, night, s.checklist, s.notes)
    name = f"ficha-{s.night_date.isoformat()}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"',
                                                                "Cache-Control": "no-store"})


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: uuid.UUID, user: CurrentUser, db: DB):
    from .processing_routes import purge_session

    s = await _own_session(db, user, session_id)
    await purge_session(db, user, s)  # Fases 3 e 4: fotos, resultados e cota de armazenamento
    await db.delete(s)
    await db.commit()
