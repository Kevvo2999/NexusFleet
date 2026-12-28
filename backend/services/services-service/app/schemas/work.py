"""Esquemas de trabajadores, trabajo realizado, entrega y correcciones."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import SignerType
from app.schemas.ids import UserId


def _text(minimum: int, maximum: int):
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)
    ]


Name = _text(2, 120)
Color = _text(1, 50)
ServiceText = _text(1, 500)


class WorkerCreateRequest(BaseModel):
    full_name: Name


class WorkerUpdateRequest(BaseModel):
    full_name: Name | None = None
    is_active: bool | None = None


class WorkerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    is_active: bool
    created_at: datetime


class WorkRequest(BaseModel):
    worker_id: str
    service: ServiceText
    vehicle_color: Color
    has_baby_seat: bool = False


class DeliveryRequest(BaseModel):
    signer_name: Name
    signer_type: SignerType
    # PNG en base64; el límite real se comprueba sobre los bytes.
    signature_png: str = Field(min_length=1, max_length=420_000)


class CorrectionRequest(BaseModel):
    reason: _text(5, 500)
    worker_id: str | None = None
    service: ServiceText | None = None
    vehicle_color: Color | None = None
    has_baby_seat: bool | None = None


class CorrectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    reason: str
    changes: dict[str, Any]
    corrected_by: UserId
    corrected_at: datetime
