"""Operaciones de negocio sobre vehículos."""

from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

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
        "branch": vehicle.branch,
        "status": vehicle.status,
    }


async def list_vehicles(
    db: AsyncSession,
    organization_id: UUID,
    *,
    vehicle_status: VehicleStatus | None = None,
    branch: str | None = None,
) -> list[Vehicle]:
    statement = select(Vehicle).where(Vehicle.organization_id == organization_id)
    if vehicle_status is not None:
        statement = statement.where(Vehicle.status == vehicle_status)
    if branch:
        statement = statement.where(Vehicle.branch == branch.strip())

    result = await db.execute(statement.order_by(Vehicle.created_at, Vehicle.plate))
    return list(result.scalars().all())


async def get_vehicle(
    db: AsyncSession, organization_id: UUID, vehicle_id: UUID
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


async def create_vehicle(
    db: AsyncSession, organization_id: UUID, payload: VehicleCreateRequest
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

    vehicle = Vehicle(
        id=uuid4(),
        organization_id=organization_id,
        plate=plate,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        year=payload.year,
        branch=payload.branch.strip(),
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
    organization_id: UUID,
    vehicle_id: UUID,
    payload: VehicleUpdateRequest,
) -> Vehicle:
    vehicle = await get_vehicle(db, organization_id, vehicle_id)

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
    if payload.branch is not None:
        vehicle.branch = payload.branch.strip()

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
    db: AsyncSession, organization_id: UUID, vehicle_id: UUID
) -> list[VehicleStatusHistory]:
    await get_vehicle(db, organization_id, vehicle_id)
    result = await db.execute(
        select(VehicleStatusHistory)
        .where(VehicleStatusHistory.vehicle_id == vehicle_id)
        .order_by(VehicleStatusHistory.changed_at, VehicleStatusHistory.id)
    )
    return list(result.scalars().all())


async def get_internal_vehicle(db: AsyncSession, vehicle_id: UUID) -> Vehicle:
    """Lectura interna sin filtro de organización (solo red Docker)."""
    vehicle = await db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado.",
        )
    return vehicle


async def lock_vehicle(db: AsyncSession, vehicle_id: UUID) -> Vehicle | None:
    """Bloquea la fila: el estado y los bloqueos se deciden sin carreras."""
    return await db.scalar(
        select(Vehicle)
        .where(Vehicle.id == vehicle_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def has_active_block(db: AsyncSession, vehicle_id: UUID) -> bool:
    return bool(
        await db.scalar(
            select(exists().where(VehicleBlock.vehicle_id == vehicle_id, VehicleBlock.active))
        )
    )


def change_status(
    db: AsyncSession, vehicle: Vehicle, new_status: VehicleStatus, changed_by: UUID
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
    vehicle_id: UUID,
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
