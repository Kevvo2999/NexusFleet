"""Máquina de estados y reglas de negocio de las solicitudes de servicio."""

import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients import (
    UpstreamError,
    UpstreamNotFound,
    UsersInternalClient,
    VehiclesInternalClient,
)
from app.core.deps import Identity
from app.events.outbox import add_event
from app.models import (
    ACTIVE_SERVICE_STATUSES,
    ServiceRequest,
    ServiceStatus,
    ServiceStatusHistory,
    ServiceType,
    UserRole,
)
from app.schemas.services import (
    ServiceRequestCreateRequest,
    ServiceRequestTransitionRequest,
)

logger = logging.getLogger("app.services")

# Transiciones permitidas por la máquina de estados.
ALLOWED_TRANSITIONS: dict[ServiceStatus, frozenset[ServiceStatus]] = {
    ServiceStatus.PENDING: frozenset(
        {
            ServiceStatus.ACCEPTED,
            ServiceStatus.REJECTED,
            ServiceStatus.CANCELLED,
        }
    ),
    ServiceStatus.ACCEPTED: frozenset(
        {ServiceStatus.IN_PROGRESS, ServiceStatus.CANCELLED}
    ),
    ServiceStatus.IN_PROGRESS: frozenset({ServiceStatus.COMPLETED}),
    ServiceStatus.COMPLETED: frozenset(),
    ServiceStatus.REJECTED: frozenset(),
    ServiceStatus.CANCELLED: frozenset(),
}

REQUESTER_ROLES = frozenset(
    {UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.OPERATOR}
)
PROVIDER_ROLES = frozenset(
    {
        UserRole.ADMIN,
        UserRole.SUPERVISOR,
        UserRole.OPERATOR,
        UserRole.TECHNICIAN,
    }
)

VEHICLE_AVAILABLE = "AVAILABLE"
VEHICLE_IN_SERVICE = "IN_SERVICE"
VEHICLE_IN_MAINTENANCE = "IN_MAINTENANCE"


def _vehicle_status_for(
    service_type: ServiceType, target: ServiceStatus
) -> str | None:
    """Estado al que debe pasar el vehículo tras la transición."""
    if target == ServiceStatus.IN_PROGRESS:
        if service_type == ServiceType.WASH:
            return VEHICLE_IN_SERVICE
        return VEHICLE_IN_MAINTENANCE
    if target in {
        ServiceStatus.COMPLETED,
        ServiceStatus.REJECTED,
        ServiceStatus.CANCELLED,
    }:
        return VEHICLE_AVAILABLE
    return None


def order_data(request: ServiceRequest) -> dict:
    return {
        "order_id": request.id,
        "vehicle_id": request.vehicle_id,
        "requester_org_id": request.requester_org_id,
        "provider_org_id": request.provider_org_id,
        "type": request.type,
        "status": request.status,
        "plate": request.vehicle_plate,
    }


def _is_participant(identity: Identity, request: ServiceRequest) -> bool:
    return identity.organization_id in {
        request.requester_org_id,
        request.provider_org_id,
    }


async def _get_request(
    db: AsyncSession,
    request_id: UUID,
    *,
    for_update: bool = False,
) -> ServiceRequest:
    statement = select(ServiceRequest).where(ServiceRequest.id == request_id)
    if for_update:
        # populate_existing: con la fila bloqueada se leen sus datos actuales,
        # no los que la sesión ya tuviera en memoria.
        statement = statement.with_for_update().execution_options(populate_existing=True)

    result = await db.execute(statement)
    request = result.scalar_one_or_none()
    if request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solicitud no encontrada.",
        )
    return request


async def get_request(
    db: AsyncSession, identity: Identity, request_id: UUID, *, for_update: bool = False
) -> ServiceRequest:
    request = await _get_request(db, request_id, for_update=for_update)
    if not _is_participant(identity, request):
        # 404 intencional: no se revela la existencia de solicitudes ajenas.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solicitud no encontrada.",
        )
    return request


async def get_internal_request(db: AsyncSession, request_id: UUID) -> ServiceRequest:
    """Sin filtro por organización: solo para otros microservicios."""
    return await _get_request(db, request_id)


async def list_requests(
    db: AsyncSession,
    identity: Identity,
    *,
    request_status: ServiceStatus | None = None,
    vehicle_id: UUID | None = None,
    delivered: bool | None = None,
) -> list[ServiceRequest]:
    statement = select(ServiceRequest).where(
        or_(
            ServiceRequest.requester_org_id == identity.organization_id,
            ServiceRequest.provider_org_id == identity.organization_id,
        )
    )
    if request_status is not None:
        statement = statement.where(ServiceRequest.status == request_status)
    if vehicle_id is not None:
        statement = statement.where(ServiceRequest.vehicle_id == vehicle_id)
    if delivered is not None:
        column = ServiceRequest.delivered_at
        statement = statement.where(column.is_not(None) if delivered else column.is_(None))

    result = await db.execute(
        statement.order_by(ServiceRequest.created_at.desc(), ServiceRequest.id)
    )
    return list(result.scalars().all())


async def list_history(
    db: AsyncSession, identity: Identity, request_id: UUID
) -> list[ServiceStatusHistory]:
    await get_request(db, identity, request_id)
    result = await db.execute(
        select(ServiceStatusHistory)
        .where(ServiceStatusHistory.service_request_id == request_id)
        .order_by(ServiceStatusHistory.changed_at, ServiceStatusHistory.id)
    )
    return list(result.scalars().all())


async def create_request(
    db: AsyncSession,
    identity: Identity,
    payload: ServiceRequestCreateRequest,
    users_client: UsersInternalClient,
    vehicles_client: VehiclesInternalClient,
    request_id: str,
) -> ServiceRequest:
    if payload.provider_org_id == identity.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes solicitar servicios a tu propia organización.",
        )

    try:
        linked = await users_client.check_link(
            identity.organization_id,
            payload.provider_org_id,
            request_id,
        )
    except UpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de usuarios no está disponible.",
        ) from exc

    if not linked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No existe un vínculo activo con la organización proveedora.",
        )

    try:
        vehicle = await vehicles_client.get_vehicle(payload.vehicle_id, request_id)
    except UpstreamNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado.",
        ) from exc
    except UpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de vehículos no está disponible.",
        ) from exc

    if str(vehicle.get("organization_id")) != str(identity.organization_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado en tu organización.",
        )

    active = await db.execute(
        select(ServiceRequest.id).where(
            ServiceRequest.vehicle_id == payload.vehicle_id,
            ServiceRequest.status.in_(ACTIVE_SERVICE_STATUSES),
        )
    )
    if active.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El vehículo ya tiene una solicitud activa.",
        )

    service_request = ServiceRequest(
        id=uuid4(),  # se asigna aquí para referenciarlo en el evento
        vehicle_id=payload.vehicle_id,
        requester_org_id=identity.organization_id,
        provider_org_id=payload.provider_org_id,
        type=payload.type,
        status=ServiceStatus.PENDING,
        notes=payload.notes.strip() if payload.notes else None,
        vehicle_plate=vehicle.get("plate"),
        vehicle_model=f"{vehicle.get('brand', '')} {vehicle.get('model', '')}".strip() or None,
        created_by=identity.user_id,
        version=1,
    )
    db.add(service_request)

    # Mismo COMMIT que la orden: o existen ambos, o ninguno (patrón outbox).
    add_event(
        db,
        event_type="orden.creada",
        aggregate_type="orden",
        aggregate_id=service_request.id,
        aggregate_version=service_request.version,
        organization_id=service_request.requester_org_id,
        data={
            **order_data(service_request),
            "notes": service_request.notes,
            "created_by": identity.user_id,
        },
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El vehículo ya tiene una solicitud activa.",
        ) from exc

    await db.refresh(service_request)
    return service_request


async def transition_request(
    db: AsyncSession,
    identity: Identity,
    request_id: UUID,
    payload: ServiceRequestTransitionRequest,
    vehicles_client: VehiclesInternalClient,
    request_id_header: str,
) -> ServiceRequest:
    request = await _get_request(db, request_id, for_update=True)

    if not _is_participant(identity, request):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solicitud no encontrada.",
        )

    target = payload.to_status
    if target not in ALLOWED_TRANSITIONS[request.status]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Transición no permitida: {request.status.value} → "
                f"{target.value}."
            ),
        )

    if target == ServiceStatus.CANCELLED:
        allowed = (
            identity.organization_id == request.requester_org_id
            and identity.role in REQUESTER_ROLES
        )
    else:
        allowed = (
            identity.organization_id == request.provider_org_id
            and identity.role in PROVIDER_ROLES
        )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para realizar esta transición.",
        )

    vehicle_id = request.vehicle_id
    vehicle_status = _vehicle_status_for(request.type, target)
    previous_vehicle_status: str | None = None

    if vehicle_status is not None:
        try:
            result = await vehicles_client.update_status(
                vehicle_id,
                vehicle_status,
                identity.user_id,
                request_id_header,
            )
        except UpstreamError as exc:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="El servicio de vehículos no está disponible.",
            ) from exc
        previous_vehicle_status = result.get("previous_status")

    from_status = request.status
    request.status = target
    request.version += 1
    request.updated_at = datetime.now(timezone.utc)
    comment = payload.comment.strip() if payload.comment else None
    db.add(
        ServiceStatusHistory(
            service_request_id=request.id,
            from_status=from_status,
            to_status=target,
            changed_by=identity.user_id,
            comment=comment,
        )
    )
    add_event(
        db,
        event_type="orden.estado-cambiado",
        aggregate_type="orden",
        aggregate_id=request.id,
        aggregate_version=request.version,
        organization_id=request.requester_org_id,
        data={
            **order_data(request),
            "from_status": from_status,
            "to_status": target,
            "changed_by": identity.user_id,
            "changed_by_org_id": identity.organization_id,
            "comment": comment,
        },
    )

    try:
        await db.commit()
    except Exception as exc:  # noqa: BLE001 - se compensa el cambio externo
        await db.rollback()
        if vehicle_status is not None and previous_vehicle_status is not None:
            try:
                await vehicles_client.update_status(
                    vehicle_id,
                    previous_vehicle_status,
                    identity.user_id,
                    request_id_header,
                )
            except UpstreamError as compensation_error:
                logger.warning(
                    "No se pudo compensar el estado del vehículo",
                    extra={
                        "event": "vehicle_compensation_failed",
                        "upstream": "vehicles-service",
                        "error_type": type(compensation_error).__name__,
                    },
                )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo completar la transición de la solicitud.",
        ) from exc

    await db.refresh(request)
    return request
