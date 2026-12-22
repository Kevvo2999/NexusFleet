"""Esquemas de vínculos entre organizaciones."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import LinkStatus


class OrganizationLinkCreateRequest(BaseModel):
    provider_org_id: UUID = Field(
        description="Organización con la que se quiere crear el vínculo."
    )


class OrganizationLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    requester_org_id: UUID
    provider_org_id: UUID
    status: LinkStatus
    created_at: datetime
