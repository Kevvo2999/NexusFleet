"""Enumeraciones del dominio de usuarios."""

import enum


class OrganizationType(str, enum.Enum):
    RENTAL = "RENTAL"
    WASH_CENTER = "WASH_CENTER"
    WORKSHOP = "WORKSHOP"
    FLEET_OPERATOR = "FLEET_OPERATOR"


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    SUPERVISOR = "SUPERVISOR"
    OPERATOR = "OPERATOR"
    TECHNICIAN = "TECHNICIAN"


class LinkStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
