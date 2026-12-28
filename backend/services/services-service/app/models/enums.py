"""Enumeraciones del dominio de solicitudes de servicio."""

import enum


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    SUPERVISOR = "SUPERVISOR"
    OPERATOR = "OPERATOR"
    TECHNICIAN = "TECHNICIAN"


class ServiceType(str, enum.Enum):
    WASH = "WASH"
    MAINTENANCE = "MAINTENANCE"


class ServiceStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class SignerType(str, enum.Enum):
    """Quién recibe el vehículo."""

    COMPANY_EMPLOYEE = "COMPANY_EMPLOYEE"
    OWNER = "OWNER"


ACTIVE_SERVICE_STATUSES = frozenset(
    {
        ServiceStatus.PENDING,
        ServiceStatus.ACCEPTED,
        ServiceStatus.IN_PROGRESS,
    }
)
