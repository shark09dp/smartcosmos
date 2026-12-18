"""Fase 2: locais de observação, cidades (GeoNames), eventos astronômicos e sessões planejadas."""
import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk


class GeoPlace(Base):
    """Cidade do GeoNames (cities1000, CC BY 4.0). Global, só leitura; usada na busca de locais e para achar o fuso."""

    __tablename__ = "geo_places"

    geoname_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    ascii_name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    admin1: Mapped[str | None] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[int | None] = mapped_column(Integer)
    population: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    timezone: Mapped[str] = mapped_column(String(40), nullable=False)

    __table_args__ = (
        Index("ix_geo_places_search", func.lower(ascii_name), postgresql_ops={"lower(ascii_name)": "text_pattern_ops"}),
        Index("ix_geo_places_lat", "latitude"),
    )


class Location(UUIDPk, Timestamps, Base):
    """Local de observação do usuário (casa, sítio, mirante...)."""

    __tablename__ = "locations"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    timezone: Mapped[str] = mapped_column(String(40), nullable=False)
    bortle: Mapped[int | None] = mapped_column(SmallInteger)
    notes: Mapped[str | None] = mapped_column(String(1000))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    geoname_id: Mapped[int | None] = mapped_column(BigInteger)


class AstroEvent(UUIDPk, Base):
    """Evento do calendário (global). `code` é estável entre regerações: a carga faz upsert por ele, então sessões
    ligadas a um evento continuam apontando para o mesmo registro."""

    __tablename__ = "astro_events"

    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    year: Mapped[int] = mapped_column(SmallInteger, index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    summary: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    peak_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    importance: Mapped[int] = mapped_column(SmallInteger, default=1, nullable=False)  # 1 menor, 2 médio, 3 destaque
    source: Mapped[str] = mapped_column(String(20), default="calculated", nullable=False)  # calculated | imo
    data: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class ImagingSession(UUIDPk, Timestamps, Base):
    """Sessão de fotografia: na Fase 2, o plano da noite; na Fase 3, recebe os frames enviados."""

    __tablename__ = "imaging_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    night_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="planned", nullable=False)  # planned | done | cancelled
    location_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("locations.id", ondelete="SET NULL"))
    rig_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("equipment_rigs.id", ondelete="SET NULL"))
    event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("astro_events.id", ondelete="SET NULL"))
    target_key: Mapped[str | None] = mapped_column(String(60))  # catálogo, "moon", "planet:x" ou "custom:<uuid>"
    checklist: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    # Retrato do plano no momento do cálculo (local, kit, resumo da noite, configurações): a ficha continua legível
    # mesmo se o local ou o kit forem apagados depois.
    plan: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)


class CustomTarget(UUIDPk, Timestamps, Base):
    """Alvo digitado pelo usuário (RA/Dec). Entra no planejador e no plate solving com a chave "custom:<id>"."""

    __tablename__ = "custom_targets"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), default="other", nullable=False)
    ra_hours: Mapped[float] = mapped_column(Float, nullable=False)
    dec_deg: Mapped[float] = mapped_column(Float, nullable=False)
    size_arcmin: Mapped[float | None] = mapped_column(Float)
    magnitude: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(String(500))


class EventAlert(UUIDPk, Timestamps, Base):
    """Lembrete de um evento do calendário: o beat cria a notificação `remind_hours_before` horas antes do pico."""

    __tablename__ = "event_alerts"
    __table_args__ = (UniqueConstraint("user_id", "event_id", name="uq_event_alerts_user_event"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("astro_events.id", ondelete="CASCADE"), nullable=False)
    remind_hours_before: Mapped[int] = mapped_column(SmallInteger, default=24, nullable=False)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(UUIDPk, Base):
    """Aviso dentro do app (sino do topo). Sem e-mail por enquanto (não há SMTP)."""

    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
