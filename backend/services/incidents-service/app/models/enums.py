"""Enumeraciones del dominio de incidentes."""

import enum


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    SUPERVISOR = "SUPERVISOR"
    OPERATOR = "OPERATOR"
    TECHNICIAN = "TECHNICIAN"


class IncidentType(str, enum.Enum):
    DAMAGE = "DAMAGE"
    MECHANICAL_FAILURE = "MECHANICAL_FAILURE"
    ACCIDENT = "ACCIDENT"
    THEFT = "THEFT"
    OTHER = "OTHER"


class IncidentSeverity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class IncidentStatus(str, enum.Enum):
    REPORTED = "REPORTED"
    IN_REVIEW = "IN_REVIEW"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    DISMISSED = "DISMISSED"


class EvidenceStatus(str, enum.Enum):
    PENDING = "PENDING"  # URL entregada; el archivo aún no está comprobado
    READY = "READY"  # archivo guardado y verificado
