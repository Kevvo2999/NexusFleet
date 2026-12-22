"""Esquemas de organizaciones."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import OrganizationType
from app.schemas.users import UserRead


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: OrganizationType
    is_active: bool
    created_at: datetime


class RegisterOrganizationResponse(BaseModel):
    organization: OrganizationRead
    user: UserRead
