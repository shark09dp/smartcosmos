"""Importa todos os modelos (o Alembic e os testes enxergam o metadata completo)."""
from .ai import AIProvider, AITaskRouting, AIUsageLog, AppSetting, AuditLog
from .base import Base
from .equipment import CameraCatalog, EquipmentProfile, EquipmentRig
from .plan import Plan, QuotaReservation, UsageCounter
from .user import RefreshToken, User

__all__ = [
    "Base", "User", "RefreshToken", "Plan", "UsageCounter", "QuotaReservation",
    "EquipmentProfile", "EquipmentRig", "CameraCatalog",
    "AIProvider", "AITaskRouting", "AIUsageLog", "AppSetting", "AuditLog",
]
