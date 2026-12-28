"""Trabajadores de un lavadero o taller. No necesitan cuenta en el sistema."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Identity
from app.events.ids import new_id
from app.models import Worker
from app.schemas.work import WorkerUpdateRequest


def _name_key(full_name: str) -> str:
    """"ana  Pérez" y "Ana Pérez" son la misma persona."""
    return " ".join(full_name.split()).casefold()


async def _commit(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un trabajador registrado con ese nombre.",
        ) from exc


async def list_workers(
    db: AsyncSession, identity: Identity, *, active: bool | None = None
) -> list[Worker]:
    statement = select(Worker).where(Worker.organization_id == identity.organization_id)
    if active is not None:
        statement = statement.where(Worker.is_active == active)
    return list(await db.scalars(statement.order_by(Worker.is_active.desc(), Worker.name_key)))


async def get_worker(db: AsyncSession, identity: Identity, worker_id: str) -> Worker:
    worker = await db.scalar(
        select(Worker).where(
            Worker.id == worker_id, Worker.organization_id == identity.organization_id
        )
    )
    if worker is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Trabajador no encontrado."
        )
    return worker


async def get_active_worker(db: AsyncSession, identity: Identity, worker_id: str) -> Worker:
    worker = await get_worker(db, identity, worker_id)
    if not worker.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ese trabajador está dado de baja."
        )
    return worker


async def create_worker(db: AsyncSession, identity: Identity, full_name: str) -> Worker:
    worker = Worker(
        id=new_id("wrk"),
        organization_id=identity.organization_id,
        full_name=full_name,
        name_key=_name_key(full_name),
        is_active=True,
        created_by=identity.user_id,
    )
    db.add(worker)
    await _commit(db)
    return worker


async def update_worker(
    db: AsyncSession, identity: Identity, worker_id: str, payload: WorkerUpdateRequest
) -> Worker:
    """No hay borrado: los trabajos ya hechos conservan a su responsable."""
    worker = await get_worker(db, identity, worker_id)
    if payload.full_name is not None:
        worker.full_name = payload.full_name
        worker.name_key = _name_key(payload.full_name)
    if payload.is_active is not None:
        worker.is_active = payload.is_active
    await _commit(db)
    return worker
