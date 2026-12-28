"""Endpoints internos del vehicles-service.

No se exponen a través del gateway; solo son accesibles desde ``nexus-network``.
"""


from fastapi import APIRouter

from app.core.deps import DbSession
from app.models import Vehicle
from app.schemas.ids import VehicleId
from app.schemas.vehicles import (
    InternalVehicleStatusUpdateRequest,
    InternalVehicleStatusUpdateResponse,
    VehicleRead,
)
from app.services import vehicle_service

router = APIRouter(prefix="/internal/vehicles", tags=["internal"])


@router.get("/{vehicle_id}", response_model=VehicleRead)
async def get_internal_vehicle(vehicle_id: VehicleId, db: DbSession) -> Vehicle:
    """Devuelve un vehículo sin filtrar por organización (uso interno)."""
    return await vehicle_service.get_internal_vehicle(db, vehicle_id)


@router.patch(
    "/{vehicle_id}/status",
    response_model=InternalVehicleStatusUpdateResponse,
)
async def update_internal_status(
    vehicle_id: VehicleId,
    payload: InternalVehicleStatusUpdateRequest,
    db: DbSession,
) -> InternalVehicleStatusUpdateResponse:
    """Cambia el estado y registra historial (uso interno)."""
    vehicle, previous_status = await vehicle_service.update_internal_status(
        db, vehicle_id, payload
    )
    return InternalVehicleStatusUpdateResponse(
        vehicle=VehicleRead.model_validate(vehicle),
        previous_status=previous_status,
    )
