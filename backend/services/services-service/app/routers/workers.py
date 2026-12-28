"""Trabajadores de la organización."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentIdentity, DbSession, require_roles
from app.models import UserRole, Worker
from app.schemas.work import WorkerCreateRequest, WorkerRead, WorkerUpdateRequest
from app.services import worker_service

router = APIRouter(prefix="/trabajadores", tags=["workers"])
managers = require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)


@router.get("", response_model=list[WorkerRead])
async def list_workers(
    db: DbSession, identity: CurrentIdentity, active: bool | None = None
) -> list[Worker]:
    return await worker_service.list_workers(db, identity, active=active)


@router.post("", response_model=WorkerRead, status_code=status.HTTP_201_CREATED)
async def create_worker(
    payload: WorkerCreateRequest, db: DbSession, identity=Depends(managers)
) -> Worker:
    return await worker_service.create_worker(db, identity, payload.full_name)


@router.patch("/{worker_id}", response_model=WorkerRead, summary="Renombrar, dar de baja o reactivar")
async def update_worker(
    worker_id: str, payload: WorkerUpdateRequest, db: DbSession, identity=Depends(managers)
) -> Worker:
    return await worker_service.update_worker(db, identity, worker_id, payload)
