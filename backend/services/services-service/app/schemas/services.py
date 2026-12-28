"""Esquemas del dominio de solicitudes de servicio."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import ServiceStatus, ServiceType, SignerType
from app.schemas.ids import HistoryId, OrderId, OrgId, UserId, VehicleId


class ServiceRequestCreateRequest(BaseModel):
    vehicle_id: VehicleId
    provider_org_id: OrgId
    type: ServiceType
    notes: str | None = Field(default=None, max_length=2000)


class ServiceRequestTransitionRequest(BaseModel):
    to_status: ServiceStatus
    comment: str | None = Field(default=None, max_length=2000)


class ServiceRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: OrderId
    vehicle_id: VehicleId
    requester_org_id: OrgId
    provider_org_id: OrgId
    type: ServiceType
    status: ServiceStatus
    version: int
    notes: str | None
    vehicle_plate: str | None
    vehicle_model: str | None
    vehicle_color: str | None
    has_baby_seat: bool | None
    service: str | None
    worker_id: str | None
    worker_name: str | None
    signer_name: str | None
    signer_type: SignerType | None
    delivered_at: datetime | None
    delivered_by: UserId | None
    created_by: UserId
    created_at: datetime
    updated_at: datetime


class ServiceStatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: HistoryId
    service_request_id: OrderId
    from_status: ServiceStatus
    to_status: ServiceStatus
    changed_by: UserId
    changed_at: datetime
    comment: str | None
