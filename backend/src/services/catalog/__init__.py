"""Catálogo global de equipamentos (valores nominais dos fabricantes) e sua carga idempotente.

Cada item é validado pelo mesmo schema do cadastro do usuário (schemas/equipment.py): um dado errado no catálogo
derruba o seed, não chega à tela. A carga atualiza por (tipo, marca, modelo) e apaga o que saiu da lista; o
equipamento do usuário não aponta para o catálogo, então nada dele é afetado.
"""
from sqlalchemy import delete, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.equipment import EquipmentCatalog
from ...schemas.equipment import validate_catalog_specs
from .cameras import CAMERAS
from .filters import FILTERS
from .mounts import MOUNTS
from .optics import LENSES, TELESCOPES
from .smart import SMART_TELESCOPES
from .visual import ACCESSORIES, EYEPIECES

CATALOG: list[dict] = [*CAMERAS, *LENSES, *TELESCOPES, *MOUNTS, *FILTERS, *EYEPIECES, *ACCESSORIES, *SMART_TELESCOPES]


def validated_catalog() -> list[dict]:
    seen: set[tuple[str, str, str]] = set()
    out = []
    for item in CATALOG:
        key = (item["kind"], item["brand"], item["model"])
        if key in seen:
            raise ValueError(f"Item repetido no catálogo: {key}")
        seen.add(key)
        out.append({**item, "specs": validate_catalog_specs(item["kind"], item["specs"])})
    return out


async def seed_equipment_catalog(db: AsyncSession) -> dict[str, int]:
    items = validated_catalog()
    for values in items:
        stmt = insert(EquipmentCatalog).values(**values)
        await db.execute(stmt.on_conflict_do_update(
            constraint="uq_equipment_catalog_item",
            set_={k: v for k, v in values.items() if k not in ("kind", "brand", "model")},
        ))
    keys = [(i["kind"], i["brand"], i["model"]) for i in items]
    await db.execute(delete(EquipmentCatalog).where(
        tuple_(EquipmentCatalog.kind, EquipmentCatalog.brand, EquipmentCatalog.model).not_in(keys)
    ))
    counts: dict[str, int] = {}
    for i in items:
        counts[i["kind"]] = counts.get(i["kind"], 0) + 1
    return counts
