import uuid

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk

EQUIPMENT_KINDS = ("camera", "lens", "telescope", "mount", "filter")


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


class CameraCatalog(UUIDPk, Base):
    """Catálogo de câmeras populares (valores nominais do fabricante). Global, só leitura para usuários."""

    __tablename__ = "camera_catalog"

    brand: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(20), nullable=False)  # dslr | mirrorless | astro
    sensor_width_mm: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    sensor_height_mm: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    resolution_x: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_y: Mapped[int] = mapped_column(Integer, nullable=False)
    pixel_size_um: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    cfa_pattern: Mapped[str | None] = mapped_column(String(10))
    extra: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
