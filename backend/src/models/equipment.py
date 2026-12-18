import uuid

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk

EQUIPMENT_KINDS = ("camera", "lens", "telescope", "mount", "filter", "eyepiece", "accessory")


class EquipmentProfile(UUIDPk, Timestamps, Base):
    """Equipamento do usuário. `specs` é validado por um schema Pydantic diferente por `kind` (schemas/equipment.py)."""

    __tablename__ = "equipment_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    specs: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000))


class EquipmentRig(UUIDPk, Timestamps, Base):
    """Kit: a combinação usada no planejador e nas calculadoras (câmera + ótica + montagem + filtro)."""

    __tablename__ = "equipment_rigs"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    camera_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("equipment_profiles.id", ondelete="RESTRICT"), nullable=False)
    optic_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("equipment_profiles.id", ondelete="RESTRICT"), nullable=False)
    mount_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("equipment_profiles.id", ondelete="RESTRICT"))
    filter_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("equipment_profiles.id", ondelete="RESTRICT"))


class EquipmentCatalog(UUIDPk, Base):
    """Catálogo global (valores nominais do fabricante), só leitura para usuários. `specs` segue o schema do `kind`
    (schemas/equipment.py); `smart_telescope` guarda câmera, telescópio e montagem juntos. Carga: services/catalog."""

    __tablename__ = "equipment_catalog"
    __table_args__ = (UniqueConstraint("kind", "brand", "model", name="uq_equipment_catalog_item"),)

    kind: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    brand: Mapped[str] = mapped_column(String(60), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(30))
    year: Mapped[int | None] = mapped_column(Integer)
    specs: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(300))
