"""Importa todos os modelos (o Alembic e os testes enxergam o metadata completo)."""
from .ai import AIProvider, AITaskRouting, AIUsageLog, AppSetting, AuditLog
from .base import Base
from .equipment import EquipmentCatalog, EquipmentProfile, EquipmentRig
from .help import HelpGuideView
from .plan import Plan, QuotaReservation, UsageCounter
from .processing import AstroFrame, ProcessingJob
from .sky import AstroEvent, CustomTarget, EventAlert, GeoPlace, ImagingSession, Location, Notification
from .user import RefreshToken, User

__all__ = [
    "Base", "User", "RefreshToken", "Plan", "UsageCounter", "QuotaReservation",
    "EquipmentProfile", "EquipmentRig", "EquipmentCatalog",
    "AIProvider", "AITaskRouting", "AIUsageLog", "AppSetting", "AuditLog",
    "GeoPlace", "Location", "AstroEvent", "ImagingSession", "CustomTarget", "EventAlert", "Notification",
    "AstroFrame", "ProcessingJob", "HelpGuideView",
]
