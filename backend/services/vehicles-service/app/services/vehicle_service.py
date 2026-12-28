"""Operaciones de negocio sobre vehículos."""

from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients import UpstreamError, UsersInternalClient
from app.events.ids import new_id
from app.events.outbox import add_event
from app.models import Vehicle, VehicleBlock, VehicleStatus, VehicleStatusHistory
from app.schemas.vehicles import (
    InternalVehicleStatusUpdateRequest,
    VehicleCreateRequest,
    VehicleUpdateRequest,
)


def _vehicle_data(vehicle: Vehicle) -> dict:
    return {
        "vehicle_id": vehicle.id,
        "organization_id": vehicle.organization_id,
        "plate": vehicle.plate,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "year": vehicle.year,
        "branch_id": vehicle.branch_id,
        "status": vehicle.status,
    }


async def list_vehicles(
    db: AsyncSession,
    organization_id: str,
    *,
    vehicle_status: VehicleStatus | None = None,
    branch_id: str | None = None,
) -> list[Vehicle]:
    statement = select(Vehicle).where(Vehicle.organization_id == organization_id)
    if vehicle_status is not None:
        statement = statement.where(Vehicle.status == vehicle_status)
    if branch_id is not None:
        statement = statement.where(Vehicle.branch_id == branch_id)

    result = await db.execute(statement.order_by(Vehicle.created_at, Vehicle.plate))
    return list(result.scalars().all())


async def get_vehicle(
    db: AsyncSession, organization_id: str, vehicle_id: str
) -> Vehicle:
    result = await db.execute(
        select(Vehicle).where(
            Vehicle.id == vehicle_id,
            Vehicle.organization_id == organization_id,
        )
    )
    vehicle = result.scalar_one_or_none()
    if vehicle is None:
        # 404 intencional: no se revela la existencia de vehículos de otra organización.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado.",
        )
    return vehicle


def add_update_event(db: AsyncSession, vehicle: Vehicle) -> None:
    vehicle.version += 1
    add_event(
        db,
        event_type="vehiculo.actualizado",
        aggregate_type="vehiculo",
        aggregate_id=vehicle.id,
        aggregate_version=vehicle.version,
        organization_id=vehicle.organization_id,
        data=_vehicle_data(vehicle),
    )


async def _require_branch(
    users: UsersInternalClient, organization_id: str, branch_id: str, request_id: str
) -> None:
    """La sucursal debe ser de la empresa y estar activa."""
    try:
        branch = await users.get_branch(organization_id, branch_id, request_id)
    except UpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo comprobar la sucursal. Intenta de nuevo.",
            headers={"Retry-After": "5"},
        ) from exc
    if branch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Sucursal no encontrada."
        )
    if not branch["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="La sucursal está dada de baja."
        )


async def create_vehicle(
    db: AsyncSession,
    organization_id: str,
    payload: VehicleCreateRequest,
    users: UsersInternalClient,
    request_id: str,
) -> Vehicle:
    plate = payload.plate.strip().upper()
    existing = await db.execute(
        select(Vehicle.id).where(
            Vehicle.organization_id == organization_id,
            Vehicle.plate == plate,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un vehículo con esa placa en la organización.",
        )

    await _require_branch(users, organization_id, payload.branch_id, request_id)
    vehicle = Vehicle(
        id=new_id("veh"),
        organization_id=organization_id,
        plate=plate,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        year=payload.year,
        branch_id=payload.branch_id,
        status=VehicleStatus.AVAILABLE,
        version=1,
    )
    db.add(vehicle)
    add_event(
        db,
        event_type="vehiculo.registrado",
        aggregate_type="vehiculo",
        aggregate_id=vehicle.id,
        aggregate_version=vehicle.version,
        organization_id=organization_id,
        data=_vehicle_data(vehicle),
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un vehículo con esa placa en la organización.",
        ) from exc

    await db.refresh(vehicle)
    return vehicle


async def update_vehicle(
    db: AsyncSession,
    organization_id: str,
    vehicle_id: str,
    payload: VehicleUpdateRequest,
    users: UsersInternalClient,
    request_id: str,
) -> Vehicle:
    vehicle = await get_vehicle(db, organization_id, vehicle_id)
    if payload.branch_id not in (None, vehicle.branch_id):
        await _require_branch(users, organization_id, payload.branch_id, request_id)
    # Bloqueada: la versión no se repite si a la vez cambia el estado.
    vehicle = await lock_vehicle(db, vehicle_id)

    if payload.plate is not None:
        plate = payload.plate.strip().upper()
        duplicate = await db.execute(
            select(Vehicle.id).where(
                Vehicle.organization_id == organization_id,
                Vehicle.plate == plate,
                Vehicle.id != vehicle.id,
            )
        )
        if duplicate.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un vehículo con esa placa en la organización.",
            )
        vehicle.plate = plate
    if payload.brand is not None:
        vehicle.brand = payload.brand.strip()
    if payload.model is not None:
        vehicle.model = payload.model.strip()
    if payload.year is not None:
        vehicle.year = payload.year
    if payload.branch_id is not None:
        vehicle.branch_id = payload.branch_id

    add_update_event(db, vehicle)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un vehículo con esa placa en la organización.",
        ) from exc

    await db.refresh(vehicle)
    return vehicle


async def list_history(
    db: AsyncSession, organization_id: str, vehicle_id: str
) -> list[VehicleStatusHistory]:
    await get_vehicle(db, organization_id, vehicle_id)
    result = await db.execute(
        select(VehicleStatusHistory)
        .where(VehicleStatusHistory.vehicle_id == vehicle_id)
        .order_by(VehicleStatusHistory.changed_at, VehicleStatusHistory.id)
    )
    return list(result.scalars().all())


async def get_internal_vehicle(db: AsyncSession, vehicle_id: str) -> Vehicle:
    """Lectura interna sin filtro de organización (solo red Docker)."""
    vehicle = await db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado.",
        )
    return vehicle


async def lock_vehicle(db: AsyncSession, vehicle_id: str) -> Vehicle | None:
    """Bloquea la fila: el estado y los bloqueos se deciden sin carreras."""
    return await db.scalar(
        select(Vehicle)
        .where(Vehicle.id == vehicle_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def has_active_block(db: AsyncSession, vehicle_id: str) -> bool:
    return bool(
        await db.scalar(
            select(exists().where(VehicleBlock.vehicle_id == vehicle_id, VehicleBlock.active))
        )
    )


def change_status(
    db: AsyncSession, vehicle: Vehicle, new_status: VehicleStatus, changed_by: str
) -> None:
    """Cambia el estado con su evento y su historial, sin confirmar la transacción."""
    previous_status = vehicle.status
    vehicle.status = new_status
    vehicle.version += 1
    add_event(
        db,
        event_type="vehiculo.estado-cambiado",
        aggregate_type="vehiculo",
        aggregate_id=vehicle.id,
        aggregate_version=vehicle.version,
        organization_id=vehicle.organization_id,
        data={
            **_vehicle_data(vehicle),
            "from_status": previous_status,
            "to_status": new_status,
            "changed_by": changed_by,
        },
    )
    db.add(
        VehicleStatusHistory(
            vehicle_id=vehicle.id,
            from_status=previous_status,
            to_status=new_status,
            changed_by=changed_by,
        )
    )


async def update_internal_status(
    db: AsyncSession,
    vehicle_id: str,
    payload: InternalVehicleStatusUpdateRequest,
) -> tuple[Vehicle, VehicleStatus]:
    """Cambia el estado y registra el historial. Uso exclusivo interno."""
    vehicle = await lock_vehicle(db, vehicle_id)
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado.",
        )
    previous_status = vehicle.status

    target = payload.status
    if target == VehicleStatus.AVAILABLE and await has_active_block(db, vehicle_id):
        # Terminó el servicio, pero sigue abierto un incidente grave.
        target = VehicleStatus.OUT_OF_SERVICE

    if previous_status == target:
        return vehicle, previous_status

    change_status(db, vehicle, target, payload.changed_by)
    await db.commit()
    await db.refresh(vehicle)
    return vehicle, previous_status
