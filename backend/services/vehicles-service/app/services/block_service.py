"""Bloqueo de disponibilidad por incidentes graves (reacción a ``incidente.*``)."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import reset_request_id, set_request_id
from app.events.clock import clock
from app.events.ids import normalize_ids
from app.models import VehicleBlock, VehicleStatus
from app.services.vehicle_service import change_status, has_active_block, lock_vehicle

BLOCKING_SEVERITIES = {"HIGH", "CRITICAL"}
FINAL_STATUSES = {"CLOSED", "DISMISSED"}


async def process_incident_event(
    session_factory: async_sessionmaker[AsyncSession], envelope: dict[str, Any]
) -> None:
    data = normalize_ids(envelope["data"])
    version = int(envelope["entityversion"])
    active = data["severity"] in BLOCKING_SEVERITIES and data["status"] not in FINAL_STATUSES
    actor = data.get("changed_by") or data["created_by"]
    clock.observe(int(envelope["lc"]))  # regla de recepción de Lamport

    # El evento que se emita conserva la correlación de la petición original.
    token = set_request_id(envelope.get("cor") or "-")
    try:
        async with session_factory() as db:
            vehicle = await lock_vehicle(db, data["vehicle_id"])
            if vehicle is None:
                return
            block = await db.get(VehicleBlock, data["incident_id"])
            if block is not None and version <= block.incident_version:
                return  # repetido o tardío
            was_active = block is not None and block.active
            if block is None:
                block = VehicleBlock(incident_id=data["incident_id"], vehicle_id=vehicle.id)
                db.add(block)
            block.incident_version = version
            block.active = active
            await db.flush()

            # Si está en lavado o taller se deja terminar: al liberarlo,
            # update_internal_status lo pasará a fuera de servicio.
            if active and vehicle.status == VehicleStatus.AVAILABLE:
                change_status(db, vehicle, VehicleStatus.OUT_OF_SERVICE, actor)
            elif (
                was_active
                and vehicle.status == VehicleStatus.OUT_OF_SERVICE
                and not await has_active_block(db, vehicle.id)
            ):
                change_status(db, vehicle, VehicleStatus.AVAILABLE, actor)
            await db.commit()
    finally:
        reset_request_id(token)
