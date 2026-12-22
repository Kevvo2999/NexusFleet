"""Modelos de SQLAlchemy del vehicles-service."""

from app.models.base import Base
from app.models.entities import Vehicle, VehicleStatusHistory
from app.models.enums import UserRole, VehicleStatus

__all__ = [
    "Base",
    "UserRole",
    "Vehicle",
    "VehicleStatus",
    "VehicleStatusHistory",
]
