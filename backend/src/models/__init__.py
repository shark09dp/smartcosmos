"""Importa todos os modelos (o Alembic e os testes enxergam o metadata completo)."""
from .ai import AIProvider, AITaskRouting, AIUsageLog, AppSetting, AuditLog
from .base import Base
from .equipment import EquipmentCatalog, EquipmentProfile, EquipmentRig
from .plan import Plan, QuotaReservation, UsageCounter
from .processing import AstroFrame, ProcessingJob
from .sky import AstroEvent, GeoPlace, ImagingSession, Location
from .user import RefreshToken, User

__all__ = [
    "Base", "User", "RefreshToken", "Plan", "UsageCounter", "QuotaReservation",
    "EquipmentProfile", "EquipmentRig", "EquipmentCatalog",
    "AIProvider", "AITaskRouting", "AIUsageLog", "AppSetting", "AuditLog",
    "GeoPlace", "Location", "AstroEvent", "ImagingSession",
    "AstroFrame", "ProcessingJob",
]
