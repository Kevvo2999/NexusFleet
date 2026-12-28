"""Esquemas del dominio de vehículos."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import VehicleStatus
from app.schemas.ids import BranchId, HistoryId, OrgId, UserId, VehicleId


class VehicleCreateRequest(BaseModel):
    plate: str = Field(min_length=1, max_length=32)
    brand: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    year: int = Field(ge=1886, le=2100)
    branch_id: BranchId

    @field_validator("plate")
    @classmethod
    def normalize_plate(cls, value: str) -> str:
        return value.strip().upper()


class VehicleUpdateRequest(BaseModel):
    plate: str | None = Field(default=None, min_length=1, max_length=32)
    brand: str | None = Field(default=None, min_length=1, max_length=80)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    year: int | None = Field(default=None, ge=1886, le=2100)
    branch_id: BranchId | None = None

    @field_validator("plate")
    @classmethod
    def normalize_plate(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @model_validator(mode="after")
    def ensure_some_change(self) -> "VehicleUpdateRequest":
        if not any(
            value is not None
            for value in (
                self.plate,
                self.brand,
                self.model,
                self.year,
                self.branch_id,
            )
        ):
            raise ValueError("Debes indicar al menos un campo a modificar.")
        return self


class VehicleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: VehicleId
    organization_id: OrgId
    plate: str
    brand: str
    model: str
    year: int
    branch_id: BranchId | None = Field(
        description="Nulo solo mientras se vincula un vehículo anterior a las sucursales."
    )
    status: VehicleStatus
    version: int
    created_at: datetime


class VehicleStatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: HistoryId
    vehicle_id: VehicleId
    from_status: VehicleStatus
    to_status: VehicleStatus
    changed_by: UserId
    changed_at: datetime


class InternalVehicleStatusUpdateRequest(BaseModel):
    status: VehicleStatus
    changed_by: UserId


class InternalVehicleStatusUpdateResponse(BaseModel):
    vehicle: VehicleRead
    previous_status: VehicleStatus
