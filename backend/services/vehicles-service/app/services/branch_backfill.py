"""Vincula con su sucursal los vehículos que solo tenían el nombre como texto.

Corre al arrancar, en segundo plano. Es idempotente: si se interrumpe, continúa
con los vehículos que falten. Cuando no queda ninguno, no hace nada.
"""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients import UsersInternalClient
from app.events.ids import new_id
from app.models import Vehicle
from app.services.vehicle_service import add_update_event, lock_vehicle

logger = logging.getLogger("app.branch_backfill")
RETRY_SECONDS = 5.0


async def link_branches(
    session_factory: async_sessionmaker[AsyncSession], users: UsersInternalClient
) -> int:
    """Devuelve cuántos vehículos vinculó."""
    async with session_factory() as db:
        rows = (
            await db.execute(
                select(Vehicle.id, Vehicle.organization_id, Vehicle.legacy_branch).where(
                    Vehicle.branch_id.is_(None), Vehicle.legacy_branch.is_not(None)
                )
            )
        ).all()

    pending: dict[tuple[str, str], list[str]] = {}
    for vehicle_id, organization_id, name in rows:
        pending.setdefault((organization_id, name), []).append(vehicle_id)

    linked = 0
    for (organization_id, name), vehicle_ids in pending.items():
        branch = await users.resolve_branch(
            organization_id, name.strip() or "Sin nombre", new_id("cor")
        )
        if branch is None:
            logger.warning(
                f"Vehículos sin vincular: no existe la organización {organization_id}",
                extra={"event": "branch_backfill_skipped"},
            )
            continue
        for vehicle_id in vehicle_ids:
            async with session_factory() as db:
                vehicle = await lock_vehicle(db, vehicle_id)
                if vehicle is None or vehicle.branch_id is not None:
                    continue  # otra réplica o un usuario ya lo hizo
                vehicle.branch_id = branch["id"]
                add_update_event(db, vehicle)
                await db.commit()
                linked += 1
    return linked


async def run_backfill(
    session_factory: async_sessionmaker[AsyncSession], users: UsersInternalClient
) -> None:
    while True:
        try:
            linked = await link_branches(session_factory, users)
        except Exception as exc:  # noqa: BLE001 - users-service o la base aún no responden
            logger.warning(
                "No se pudieron vincular las sucursales: se reintenta",
                extra={"event": "branch_backfill_retry", "error_type": type(exc).__name__},
            )
            await asyncio.sleep(RETRY_SECONDS)
            continue
        if linked:
            logger.info(
                f"Vehículos vinculados con su sucursal: {linked}",
                extra={"event": "branch_backfill_done"},
            )
        return
