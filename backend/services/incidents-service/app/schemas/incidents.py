"""Esquemas de incidentes y evidencias."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import EvidenceStatus, IncidentSeverity, IncidentStatus, IncidentType
from app.schemas.ids import OrderId, OrgId, UserId, VehicleId

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class IncidentCreateRequest(BaseModel):
    vehicle_id: VehicleId
    order_id: OrderId | None = Field(
        default=None, description="Obligatorio si reporta el lavadero o taller de la orden"
    )
    type: IncidentType
    severity: IncidentSeverity
    title: Title
    description: Text


class IncidentTransitionRequest(BaseModel):
    to_status: IncidentStatus
    comment: Text | None = None


class IncidentAssignRequest(BaseModel):
    workshop_org_id: OrgId


class DiagnosisCreateRequest(BaseModel):
    text: Text


class DiagnosisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    text: str
    author: UserId
    author_org_id: OrgId
    created_at: datetime


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: VehicleId
    plate: str
    order_id: OrderId | None
    owner_org_id: OrgId
    provider_org_id: OrgId | None
    workshop_org_id: OrgId | None
    reported_by_org_id: OrgId
    reported_by: UserId
    type: IncidentType
    severity: IncidentSeverity
    status: IncidentStatus
    title: str
    description: str
    version: int
    created_at: datetime
    updated_at: datetime


class IncidentPage(BaseModel):
    incidents: list[IncidentRead]
    next_before: str | None = Field(description="Cursor de la página siguiente")


class IncidentHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    from_status: IncidentStatus
    to_status: IncidentStatus
    changed_by: UserId
    changed_by_org_id: OrgId
    comment: str | None
    changed_at: datetime


class EvidenceCreateRequest(BaseModel):
    sha256: Annotated[str, StringConstraints(to_lower=True, pattern=r"^[0-9a-fA-F]{64}$")]
    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    content_type: Literal[
        "image/jpeg", "image/png", "image/webp", "image/heic", "video/mp4", "video/quicktime"
    ]
    size_bytes: int = Field(gt=0)


class EvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    incident_id: str
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    status: EvidenceStatus
    created_at: datetime
    download_url: str | None = Field(default=None, description="Temporal; solo si está READY")


class UploadRequest(BaseModel):
    method: str
    url: str
    headers: dict[str, str]
    expires_in: int


class EvidenceUploadResponse(BaseModel):
    evidence: EvidenceRead
    upload: UploadRequest | None = Field(
        description="Vacío si el archivo ya estaba guardado: no hace falta subirlo"
    )
