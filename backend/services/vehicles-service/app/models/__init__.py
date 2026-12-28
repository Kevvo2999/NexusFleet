"""Modelos de SQLAlchemy del vehicles-service."""

from app.models.base import Base
from app.models.entities import Vehicle, VehicleBlock, VehicleStatusHistory
from app.models.outbox import OutboxEvent
from app.models.enums import UserRole, VehicleStatus

__all__ = [
    "Base",
    "OutboxEvent",
    "UserRole",
    "Vehicle",
    "VehicleBlock",
    "VehicleStatus",
    "VehicleStatusHistory",
]
