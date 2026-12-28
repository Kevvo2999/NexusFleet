"""Endpoints autenticados de solicitudes de servicio."""


from fastapi import APIRouter, Depends, Query, Request, status

from app.core.deps import (
    CurrentIdentity,
    DbSession,
    UsersClientDep,
    VehiclesClientDep,
    require_roles,
)
from app.models import ServiceRequest, ServiceStatus, ServiceStatusHistory, UserRole
from app.schemas.ids import OrderId, VehicleId
from app.schemas.services import (
    ServiceRequestCreateRequest,
    ServiceRequestRead,
    ServiceRequestTransitionRequest,
    ServiceStatusHistoryRead,
)
from app.services import service_request_service

router = APIRouter(prefix="/ordenes", tags=["service-requests"])


@router.post(
    "",
    response_model=ServiceRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_request(
    payload: ServiceRequestCreateRequest,
    request: Request,
    db: DbSession,
    users_client: UsersClientDep,
    vehicles_client: VehiclesClientDep,
    identity=Depends(
        require_roles(UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.OPERATOR)
    ),
) -> ServiceRequest:
    request_id = getattr(request.state, "request_id", "-")
    return await service_request_service.create_request(
        db,
        identity,
        payload,
        users_client,
        vehicles_client,
        request_id,
    )


@router.get("", response_model=list[ServiceRequestRead])
async def list_requests(
    db: DbSession,
    identity: CurrentIdentity,
    request_status: ServiceStatus | None = Query(default=None, alias="status"),
    vehicle_id: VehicleId | None = None,
    delivered: bool | None = None,
) -> list[ServiceRequest]:
    return await service_request_service.list_requests(
        db,
        identity,
        request_status=request_status,
        vehicle_id=vehicle_id,
        delivered=delivered,
    )


@router.get("/{request_id}", response_model=ServiceRequestRead)
async def get_request(
    request_id: OrderId,
    db: DbSession,
    identity: CurrentIdentity,
) -> ServiceRequest:
    return await service_request_service.get_request(db, identity, request_id)


@router.post("/{request_id}/transicion", response_model=ServiceRequestRead)
async def transition_request(
    request_id: OrderId,
    payload: ServiceRequestTransitionRequest,
    request: Request,
    db: DbSession,
    vehicles_client: VehiclesClientDep,
    identity: CurrentIdentity,
) -> ServiceRequest:
    request_id_header = getattr(request.state, "request_id", "-")
    return await service_request_service.transition_request(
        db,
        identity,
        request_id,
        payload,
        vehicles_client,
        request_id_header,
    )


@router.get(
    "/{request_id}/historial",
    response_model=list[ServiceStatusHistoryRead],
)
async def get_request_history(
    request_id: OrderId,
    db: DbSession,
    identity: CurrentIdentity,
) -> list[ServiceStatusHistory]:
    return await service_request_service.list_history(
        db, identity, request_id
    )
