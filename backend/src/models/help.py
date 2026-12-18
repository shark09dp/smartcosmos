"""Métricas da ajuda: qual guia foi aberto, por quem e quando (só o id do guia; nada do que a pessoa digitou)."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPk


class HelpGuideView(UUIDPk, Base):
    __tablename__ = "help_guide_views"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    guide_id: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="f1", nullable=False)  # f1 | menu | tour | ask
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
