import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Kind = Literal["camera", "lens", "telescope", "mount", "filter", "eyepiece", "accessory"]
CatalogKind = Literal["camera", "lens", "telescope", "mount", "filter", "eyepiece", "accessory", "smart_telescope"]


class CameraSpecs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sensor_width_mm: float = Field(gt=1, lt=100)
    sensor_height_mm: float = Field(gt=1, lt=100)
    resolution_x: int = Field(gt=100, lt=30000)
    resolution_y: int = Field(gt=100, lt=30000)
    pixel_size_um: float | None = Field(default=None, gt=0.5, lt=30)
    cfa_pattern: str | None = Field(default=None, max_length=10)
    best_iso: int | None = Field(default=None, ge=50, le=409600)
    astro_modified: bool = False
    catalog_model: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def _pixel(self):
        if self.pixel_size_um is None:
            self.pixel_size_um = round(self.sensor_width_mm / self.resolution_x * 1000, 2)
        return self


class LensSpecs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    focal_mm: float = Field(gt=1, lt=2000)
    focal_max_mm: float | None = Field(default=None, gt=1, lt=2000)  # zoom: focal_mm é a menor
    f_number: float = Field(gt=0.7, lt=64)


class TelescopeSpecs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    aperture_mm: float = Field(gt=10, lt=2000)
    focal_mm: float = Field(gt=50, lt=20000)
    reducer_factor: float = Field(default=1.0, gt=0.2, le=3.0)  # redutor/barlow: 0,8x, 2x...
    design: Literal["refractor", "newtonian", "sct", "maksutov", "rc", "other"] = "other"

    @property
    def effective_focal_mm(self) -> float:
        return self.focal_mm * self.reducer_factor

    @property
    def f_number(self) -> float:
        return self.effective_focal_mm / self.aperture_mm


class MountSpecs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["fixed_tripod", "star_tracker", "equatorial", "altaz_goto"]
    guided: bool = False
    payload_kg: float | None = Field(default=None, gt=0, lt=200)

    @property
    def tracking(self) -> bool:
        return self.type in ("star_tracker", "equatorial")


class FilterSpecs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["uv_ir_cut", "light_pollution", "dual_band", "narrowband", "lunar", "solar", "other"]
    size: str | None = Field(default=None, max_length=30)
    bandpass_nm: str | None = Field(default=None, max_length=60)


class EyepieceSpecs(BaseModel):
    """Ocular (uso visual). Aumento = focal do telescópio / focal da ocular; campo real ≈ campo aparente / aumento."""

    model_config = ConfigDict(extra="forbid")

    focal_mm: float = Field(gt=1, lt=100)
    focal_max_mm: float | None = Field(default=None, gt=1, lt=100)  # zoom: focal_mm é a menor
    apparent_fov_deg: float | None = Field(default=None, ge=20, le=130)
    barrel: Literal["0.965", "1.25", "2"] = "1.25"



class AccessorySpecs(BaseModel):
    """Acessório. `factor` só para Barlow (2x, 3x) e redutor (0,8x): multiplica a focal."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["barlow", "reducer", "diagonal", "adapter", "focus_aid", "remote_shutter", "phone_adapter", "mounting", "other"]
    factor: float | None = Field(default=None, gt=0.2, le=5.0)
    barrel: str | None = Field(default=None, max_length=30)


SPECS_BY_KIND: dict[str, type[BaseModel]] = {
    "camera": CameraSpecs,
    "lens": LensSpecs,
    "telescope": TelescopeSpecs,
    "mount": MountSpecs,
    "filter": FilterSpecs,
    "eyepiece": EyepieceSpecs,
    "accessory": AccessorySpecs,
}


class SmartTelescopeSpecs(BaseModel):
    """Smart telescope do catálogo: câmera, ótica e montagem num só aparelho. Vira três equipamentos e um kit."""

    model_config = ConfigDict(extra="forbid")

    camera: CameraSpecs
    telescope: TelescopeSpecs
    mount: MountSpecs


def validate_specs(kind: str, specs: dict) -> dict:
    return SPECS_BY_KIND[kind].model_validate(specs).model_dump()


class EquipmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Kind
    name: str = Field(min_length=1, max_length=120)
    specs: dict
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _specs(self):
        self.specs = validate_specs(self.kind, self.specs)
        return self


class EquipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    name: str
    specs: dict
    notes: str | None
    created_at: datetime


class RigIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    camera_id: uuid.UUID
    optic_id: uuid.UUID
    mount_id: uuid.UUID | None = None
    filter_id: uuid.UUID | None = None


class RigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    camera_id: uuid.UUID
    optic_id: uuid.UUID
    mount_id: uuid.UUID | None
    filter_id: uuid.UUID | None


def validate_catalog_specs(kind: str, specs: dict) -> dict:
    if kind == "smart_telescope":
        return SmartTelescopeSpecs.model_validate(specs).model_dump()
    return validate_specs(kind, specs)


class CatalogItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    brand: str
    model: str
    category: str | None
    year: int | None
    specs: dict
    notes: str | None


class SmartTelescopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    catalog_id: uuid.UUID
    name: str | None = Field(default=None, min_length=1, max_length=100)


class SmartTelescopeOut(BaseModel):
    rig: RigOut
    equipment: list[EquipmentOut]


class ExposureIn(BaseModel):
    """Por kit (`rig_id`) ou pelos valores soltos (calculadora livre)."""

    model_config = ConfigDict(extra="forbid")

    rig_id: uuid.UUID | None = None
    sensor_width_mm: float | None = Field(default=None, gt=1, lt=100)
    sensor_height_mm: float | None = Field(default=None, gt=1, lt=100)
    pixel_size_um: float | None = Field(default=None, gt=0.5, lt=30)
    focal_mm: float | None = Field(default=None, gt=1, lt=20000)
    f_number: float | None = Field(default=None, gt=0.7, lt=64)
    declination_deg: float = Field(default=0.0, ge=-90, le=90)
    tracking: bool = False

    @model_validator(mode="after")
    def _complete(self):
        if self.rig_id is None:
            needed = ("sensor_width_mm", "sensor_height_mm", "pixel_size_um", "focal_mm", "f_number")
            missing = [f for f in needed if getattr(self, f) is None]
            if missing:
                raise ValueError("Informe um kit ou todos os valores: sensor, pixel, distância focal e abertura.")
        return self
