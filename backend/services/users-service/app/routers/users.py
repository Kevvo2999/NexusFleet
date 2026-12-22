"""Endpoints de usuarios protegidos por rol."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.deps import DbSession, require_roles
from app.models import User, UserRole
from app.schemas.users import UserCreateRequest, UserRead, UserUpdateRequest
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    payload: UserCreateRequest,
    db: DbSession,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> User:
    return await user_service.create_user(db, admin.organization_id, payload)


@router.get("", response_model=list[UserRead])
async def list_users(
    db: DbSession,
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
) -> list[User]:
    return await user_service.list_users(db, user.organization_id)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    db: DbSession,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> User:
    return await user_service.update_user(
        db, admin.organization_id, user_id, payload
    )
