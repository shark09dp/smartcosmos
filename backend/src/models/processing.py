"""Fases 3 e 4: frames enviados para uma sessão e jobs de processamento (empilhamento, tratamento, Copiloto)."""
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Timestamps, UUIDPk

FRAME_TYPES = ("light", "dark", "flat", "bias", "flat_dark")
FRAME_STATUSES = ("uploaded", "analyzing", "ready", "failed", "archived")  # archived: original apagado pela retenção
JOB_KINDS = ("stack", "process_preview", "process", "copilot", "analysis", "treatment_ai", "night_copilot", "photo_review", "creative")
JOB_STATUSES = ("queued", "running", "done", "failed", "cancelled")


class AstroFrame(UUIDPk, Timestamps, Base):
    """Um arquivo enviado (RAW, FITS, TIFF ou JPG). O original fica em `path` (relativo ao STORAGE_ROOT); o worker
    lê o EXIF e mede o frame (`metrics`). A nota e os avisos são calculados na hora (services/frames/diagnosis.py)."""

    __tablename__ = "astro_frames"
    __table_args__ = (UniqueConstraint("session_id", "sha256", name="uq_astro_frames_session_sha"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("imaging_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    frame_type: Mapped[str] = mapped_column(String(10), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    ext: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(400), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="uploaded", nullable=False)
    error: Mapped[str | None] = mapped_column(String(300))
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    exif: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    has_preview: Mapped[bool] = mapped_column(default=False, nullable=False)
    # Decisão da pessoa: "accept" | "reject" | None (segue a sugestão do diagnóstico).
    user_decision: Mapped[str | None] = mapped_column(String(10))


class ProcessingJob(UUIDPk, Timestamps, Base):
    """Trabalho assíncrono de uma sessão. O progresso em andamento fica no Redis (`job:<id>`); aqui ficam os parâmetros,
    o resultado (arquivos relativos ao STORAGE_ROOT e números) e a reserva de cota a confirmar ou liberar."""

    __tablename__ = "processing_jobs"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("imaging_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="queued", nullable=False)
    # Tratamento e Copiloto partem de um empilhamento.
    source_job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("processing_jobs.id", ondelete="CASCADE"))
    params: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    result: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(String(500))
    # Reservas de cota (QuotaService) a confirmar no fim: {"full_stacks": "<uuid>", "storage_bytes": "<uuid>", ...}
    reservations: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    storage_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_s: Mapped[float | None] = mapped_column(Float)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
