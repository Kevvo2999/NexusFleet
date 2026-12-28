"""Endpoints públicos autenticados de vehículos."""


from fastapi import APIRouter, Depends, Query, status

from app.core.deps import CurrentIdentity, DbSession, require_roles
from app.models import UserRole, Vehicle, VehicleStatus, VehicleStatusHistory
from app.schemas.ids import VehicleId
from app.schemas.vehicles import (
    VehicleCreateRequest,
    VehicleRead,
    VehicleStatusHistoryRead,
    VehicleUpdateRequest,
)
from app.services import vehicle_service

router = APIRouter(prefix="/vehiculos", tags=["vehicles"])


@router.post(
    "",
    response_model=VehicleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle(
    payload: VehicleCreateRequest,
    db: DbSession,
    identity=Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
) -> Vehicle:
    return await vehicle_service.create_vehicle(
        db, identity.organization_id, payload
    )


@router.get("", response_model=list[VehicleRead])
async def list_vehicles(
    db: DbSession,
    identity: CurrentIdentity,
    vehicle_status: VehicleStatus | None = Query(default=None, alias="status"),
    branch: str | None = None,
) -> list[Vehicle]:
    return await vehicle_service.list_vehicles(
        db,
        identity.organization_id,
        vehicle_status=vehicle_status,
        branch=branch,
    )


@router.get("/{vehicle_id}", response_model=VehicleRead)
async def get_vehicle(
    vehicle_id: VehicleId,
    db: DbSession,
    identity: CurrentIdentity,
) -> Vehicle:
    return await vehicle_service.get_vehicle(
        db, identity.organization_id, vehicle_id
    )


@router.patch("/{vehicle_id}", response_model=VehicleRead)
async def update_vehicle(
    vehicle_id: VehicleId,
    payload: VehicleUpdateRequest,
    db: DbSession,
    identity=Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
) -> Vehicle:
    return await vehicle_service.update_vehicle(
        db, identity.organization_id, vehicle_id, payload
    )


@router.get(
    "/{vehicle_id}/historial",
    response_model=list[VehicleStatusHistoryRead],
)
async def get_vehicle_history(
    vehicle_id: VehicleId,
    db: DbSession,
    identity: CurrentIdentity,
) -> list[VehicleStatusHistory]:
    return await vehicle_service.list_history(
        db, identity.organization_id, vehicle_id
    )
