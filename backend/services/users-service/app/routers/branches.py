"""Sucursales de la organización del usuario."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, DbSession, require_roles
from app.models import Branch, User, UserRole
from app.schemas.branches import BranchCreateRequest, BranchRead, BranchUpdateRequest
from app.schemas.ids import BranchId
from app.services import branch_service

router = APIRouter(prefix="/sucursales", tags=["branches"])


@router.get("", response_model=list[BranchRead])
async def list_branches(
    db: DbSession, user: CurrentUser, active: bool | None = None
) -> list[Branch]:
    return await branch_service.list_branches(db, user.organization_id, active=active)


@router.post("", response_model=BranchRead, status_code=status.HTTP_201_CREATED)
async def create_branch(
    payload: BranchCreateRequest,
    db: DbSession,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Branch:
    return await branch_service.create_branch(db, admin.organization_id, payload.name)


@router.get("/{branch_id}", response_model=BranchRead)
async def get_branch(branch_id: BranchId, db: DbSession, user: CurrentUser) -> Branch:
    return await branch_service.get_branch(db, user.organization_id, branch_id)


@router.patch(
    "/{branch_id}", response_model=BranchRead, summary="Renombrar, dar de baja o reactivar"
)
async def update_branch(
    branch_id: BranchId,
    payload: BranchUpdateRequest,
    db: DbSession,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Branch:
    return await branch_service.update_branch(db, admin.organization_id, branch_id, payload)
