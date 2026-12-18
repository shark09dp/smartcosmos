import uuid
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _tz(v: str) -> str:
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Fuso horário desconhecido (use o formato America/Sao_Paulo).")
    return v


class LocationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    elevation_m: int = Field(default=0, ge=-500, le=9000)
    timezone: str = Field(min_length=3, max_length=40)
    bortle: int | None = Field(default=None, ge=1, le=9)
    notes: str | None = Field(default=None, max_length=1000)
    is_default: bool = False
    geoname_id: int | None = None

    _check_tz = field_validator("timezone")(_tz)


class LocationOut(LocationIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class GeoPlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    geoname_id: int
    name: str
    admin1: str | None
    country_code: str
    latitude: float
    longitude: float
    elevation_m: int | None
    population: int
    timezone: str


class NightIn(BaseModel):
    """Por local salvo (`location_id`) ou coordenadas soltas."""

    model_config = ConfigDict(extra="forbid")

    date: date
    location_id: uuid.UUID | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    elevation_m: int = Field(default=0, ge=-500, le=9000)
    timezone: str | None = None
    rig_id: uuid.UUID | None = None
    target_key: str | None = Field(default=None, max_length=60)

    @model_validator(mode="after")
    def _where(self):
        if self.location_id is None and (self.latitude is None or self.longitude is None or not self.timezone):
            raise ValueError("Informe um local salvo ou latitude, longitude e fuso horário.")
        if self.timezone:
            _tz(self.timezone)
        return self


SessionStatus = Literal["planned", "done", "cancelled"]


class ChecklistItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=1, max_length=200)
    done: bool = False


class SessionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=160)
    night_date: date
    # Sem local: sessão só para processar fotos (Fase 3), sem plano da noite.
    location_id: uuid.UUID | None = None
    rig_id: uuid.UUID | None = None
    target_key: str | None = Field(default=None, max_length=60)
    event_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=5000)


class SessionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=160)
    status: SessionStatus | None = None
    notes: str | None = Field(default=None, max_length=5000)
    checklist: list[ChecklistItem] | None = Field(default=None, max_length=60)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    night_date: date
    status: str
    location_id: uuid.UUID | None
    rig_id: uuid.UUID | None
    event_id: uuid.UUID | None
    target_key: str | None
    checklist: list[dict]
    notes: str | None
    plan: dict
    created_at: datetime
    updated_at: datetime


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    kind: str
    title: str
    summary: str
    starts_at: datetime | None
    peak_at: datetime
    ends_at: datetime | None
    importance: int
    source: str
    data: dict


CUSTOM_KINDS = ("galaxy", "nebula", "cluster", "globular", "planetary", "dark_nebula", "region", "comet", "star", "other")


def sexagesimal(v, hours: bool) -> float:
    """Aceita número ou texto "05 35 17", "05:35:17", "5h35m17s", "-05 23 28" (RA em horas, Dec em graus)."""
    if isinstance(v, (int, float)):
        return float(v)
    text = str(v).strip().replace(",", ".")
    try:
        parts = [float(x) for x in text.replace(":", " ").replace("h", " ").replace("m", " ").replace("s", " ").replace("d", " ")
                 .replace("°", " ").replace("'", " ").replace('"', " ").split()]
    except ValueError:
        raise ValueError("Use números (ex.: 5.588) ou horas/graus, minutos e segundos (ex.: 05 35 17).")
    if not parts or len(parts) > 3:
        raise ValueError("Use números (ex.: 5.588) ou horas/graus, minutos e segundos (ex.: 05 35 17).")
    sign = -1 if text.startswith("-") else 1
    return sign * (abs(parts[0]) + (parts[1] if len(parts) > 1 else 0) / 60 + (parts[2] if len(parts) > 2 else 0) / 3600)


class CustomTargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    kind: Literal[CUSTOM_KINDS] = "other"  # type: ignore[valid-type]
    ra_hours: float = Field(ge=0, lt=24)
    dec_deg: float = Field(ge=-90, le=90)
    size_arcmin: float | None = Field(default=None, gt=0, le=3000)
    magnitude: float | None = Field(default=None, ge=-30, le=30)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("ra_hours", mode="before")
    @classmethod
    def _ra(cls, v):
        return sexagesimal(v, True)

    @field_validator("dec_deg", mode="before")
    @classmethod
    def _dec(cls, v):
        return sexagesimal(v, False)


class CustomTargetOut(CustomTargetIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str = ""
    created_at: datetime

    @model_validator(mode="after")
    def _key(self):
        self.key = f"custom:{self.id}"
        return self
