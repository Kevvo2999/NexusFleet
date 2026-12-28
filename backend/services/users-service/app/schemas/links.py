"""Esquemas de vínculos entre organizaciones."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import LinkStatus
from app.schemas.ids import LinkId, OrgId


class OrganizationLinkCreateRequest(BaseModel):
    provider_org_id: OrgId = Field(
        description="Organización con la que se quiere crear el vínculo."
    )


class OrganizationLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: LinkId
    requester_org_id: OrgId
    provider_org_id: OrgId
    status: LinkStatus
    created_at: datetime
