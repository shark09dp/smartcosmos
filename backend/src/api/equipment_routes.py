"""Equipamentos, kits, catálogo de equipamentos, smart telescopes e calculadoras. Tudo filtrado pelo usuário do token."""
import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select

from ..core.auth import DB, CurrentUser
from ..models.equipment import EquipmentCatalog, EquipmentProfile, EquipmentRig
from ..schemas.equipment import (
    CameraSpecs, CatalogItemOut, CatalogKind, EquipmentIn, EquipmentOut, ExposureIn, Kind, LensSpecs, MountSpecs, RigIn, RigOut,
    SmartTelescopeIn, SmartTelescopeOut, TelescopeSpecs, validate_catalog_specs,
)
from ..services import equipment_calc

router = APIRouter(tags=["equipment"])

OPTIC_KINDS = ("lens", "telescope")


async def _own(db, user, equipment_id: uuid.UUID, kinds: tuple[str, ...] | None = None) -> EquipmentProfile:
    eq = await db.get(EquipmentProfile, equipment_id)
    # 404 também para equipamento de outro usuário: não revela que ele existe.
    if eq is None or eq.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Equipamento não encontrado.")
    if kinds and eq.kind not in kinds:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Esperado um equipamento do tipo {' ou '.join(kinds)}.")
    return eq


@router.get("/equipment", response_model=list[EquipmentOut])
async def list_equipment(user: CurrentUser, db: DB, kind: Kind | None = None):
    q = select(EquipmentProfile).where(EquipmentProfile.user_id == user.id)
    if kind:
        q = q.where(EquipmentProfile.kind == kind)
    return (await db.execute(q.order_by(EquipmentProfile.kind, EquipmentProfile.name))).scalars().all()


@router.post("/equipment", response_model=EquipmentOut, status_code=status.HTTP_201_CREATED)
async def create_equipment(data: EquipmentIn, user: CurrentUser, db: DB):
    eq = EquipmentProfile(user_id=user.id, kind=data.kind, name=data.name.strip(), specs=data.specs, notes=data.notes)
    db.add(eq)
    await db.commit()
    await db.refresh(eq)
    return eq


@router.put("/equipment/{equipment_id}", response_model=EquipmentOut)
async def update_equipment(equipment_id: uuid.UUID, data: EquipmentIn, user: CurrentUser, db: DB):
    eq = await _own(db, user, equipment_id)
    if data.kind != eq.kind:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Não é possível mudar o tipo de um equipamento.")
    eq.name, eq.specs, eq.notes = data.name.strip(), data.specs, data.notes
    await db.commit()
    await db.refresh(eq)
    return eq


@router.delete("/equipment/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_equipment(equipment_id: uuid.UUID, user: CurrentUser, db: DB):
    eq = await _own(db, user, equipment_id)
    used = await db.scalar(
        select(EquipmentRig.name).where(
            EquipmentRig.user_id == user.id,
            or_(EquipmentRig.camera_id == eq.id, EquipmentRig.optic_id == eq.id, EquipmentRig.mount_id == eq.id, EquipmentRig.filter_id == eq.id),
        )
    )
    if used:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Este equipamento está no kit \"{used}\". Tire-o do kit antes de excluir.")
    await db.delete(eq)
    await db.commit()


async def _validate_rig(db, user, data: RigIn) -> None:
    await _own(db, user, data.camera_id, ("camera",))
    await _own(db, user, data.optic_id, OPTIC_KINDS)
    if data.mount_id:
        await _own(db, user, data.mount_id, ("mount",))
    if data.filter_id:
        await _own(db, user, data.filter_id, ("filter",))


@router.get("/rigs", response_model=list[RigOut])
async def list_rigs(user: CurrentUser, db: DB):
    return (await db.execute(select(EquipmentRig).where(EquipmentRig.user_id == user.id).order_by(EquipmentRig.name))).scalars().all()


@router.post("/rigs", response_model=RigOut, status_code=status.HTTP_201_CREATED)
async def create_rig(data: RigIn, user: CurrentUser, db: DB):
    await _validate_rig(db, user, data)
    rig = EquipmentRig(user_id=user.id, **data.model_dump())
    db.add(rig)
    await db.commit()
    await db.refresh(rig)
    return rig


@router.put("/rigs/{rig_id}", response_model=RigOut)
async def update_rig(rig_id: uuid.UUID, data: RigIn, user: CurrentUser, db: DB):
    rig = await db.get(EquipmentRig, rig_id)
    if rig is None or rig.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kit não encontrado.")
    await _validate_rig(db, user, data)
    for k, v in data.model_dump().items():
        setattr(rig, k, v)
    await db.commit()
    await db.refresh(rig)
    return rig


@router.delete("/rigs/{rig_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rig(rig_id: uuid.UUID, user: CurrentUser, db: DB):
    rig = await db.get(EquipmentRig, rig_id)
    if rig is None or rig.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kit não encontrado.")
    await db.delete(rig)
    await db.commit()


@router.get("/equipment-catalog", response_model=list[CatalogItemOut])
async def equipment_catalog(user: CurrentUser, db: DB, kind: CatalogKind | None = None, q: str | None = Query(default=None, max_length=60)):
    stmt = select(EquipmentCatalog)
    if kind:
        stmt = stmt.where(EquipmentCatalog.kind == kind)
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = stmt.where(or_(EquipmentCatalog.model.ilike(like, escape="\\"), EquipmentCatalog.brand.ilike(like, escape="\\")))
    order = (EquipmentCatalog.kind, EquipmentCatalog.brand, EquipmentCatalog.year.nulls_last(), EquipmentCatalog.model)
    return (await db.execute(stmt.order_by(*order))).scalars().all()


@router.post("/smart-telescopes", response_model=SmartTelescopeOut, status_code=status.HTTP_201_CREATED)
async def add_smart_telescope(data: SmartTelescopeIn, user: CurrentUser, db: DB):
    """Um smart telescope do catálogo vira câmera + telescópio + montagem do usuário e um kit com os três."""
    item = await db.get(EquipmentCatalog, data.catalog_id)
    if item is None or item.kind != "smart_telescope":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Smart telescope não encontrado no catálogo.")
    specs = validate_catalog_specs(item.kind, item.specs)
    name = (data.name or f"{item.brand} {item.model}").strip()
    note = f"Parte do smart telescope {item.brand} {item.model}."
    camera = EquipmentProfile(user_id=user.id, kind="camera", name=f"{name} (câmera)", notes=note,
                              specs={**specs["camera"], "catalog_model": item.model})
    optic = EquipmentProfile(user_id=user.id, kind="telescope", name=f"{name} (ótica)", specs=specs["telescope"], notes=note)
    mount = EquipmentProfile(user_id=user.id, kind="mount", name=f"{name} (montagem)", specs=specs["mount"], notes=note)
    db.add_all([camera, optic, mount])
    await db.flush()
    rig = EquipmentRig(user_id=user.id, name=name, camera_id=camera.id, optic_id=optic.id, mount_id=mount.id)
    db.add(rig)
    await db.commit()
    for obj in (camera, optic, mount, rig):
        await db.refresh(obj)
    return {"rig": rig, "equipment": [camera, optic, mount]}


async def rig_values(db, user, rig_id: uuid.UUID) -> dict:
    rig = await db.get(EquipmentRig, rig_id)
    if rig is None or rig.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kit não encontrado.")
    cam = CameraSpecs.model_validate((await _own(db, user, rig.camera_id)).specs)
    optic = await _own(db, user, rig.optic_id)
    if optic.kind == "lens":
        lens = LensSpecs.model_validate(optic.specs)
        focal, f_number = lens.focal_mm, lens.f_number
    else:
        scope = TelescopeSpecs.model_validate(optic.specs)
        focal, f_number = scope.effective_focal_mm, scope.f_number
    tracking = False
    if rig.mount_id:
        tracking = MountSpecs.model_validate((await _own(db, user, rig.mount_id)).specs).tracking
    return dict(sensor_w_mm=cam.sensor_width_mm, sensor_h_mm=cam.sensor_height_mm, pixel_um=cam.pixel_size_um,
                focal_mm=focal, f_number=f_number, tracking=tracking)


@router.post("/calculators/exposure")
async def exposure(data: ExposureIn, user: CurrentUser, db: DB):
    """Regra dos 500, NPF (simples e completa), campo de visão e escala de pixel."""
    if data.rig_id:
        v = await rig_values(db, user, data.rig_id)
        tracking = v["tracking"] or data.tracking
    else:
        v = dict(sensor_w_mm=data.sensor_width_mm, sensor_h_mm=data.sensor_height_mm, pixel_um=data.pixel_size_um,
                 focal_mm=data.focal_mm, f_number=data.f_number)
        tracking = data.tracking
    return equipment_calc.exposure_report(
        sensor_w_mm=v["sensor_w_mm"], sensor_h_mm=v["sensor_h_mm"], pixel_um=v["pixel_um"], focal_mm=v["focal_mm"],
        f_number=v["f_number"], declination_deg=data.declination_deg, tracking=tracking,
    )
