"""Gestión de usuarios dentro de una organización."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import User
from app.schemas.users import UserCreateRequest, UserUpdateRequest


async def list_users(db: AsyncSession, organization_id: UUID) -> list[User]:
    result = await db.execute(
        select(User)
        .where(User.organization_id == organization_id)
        .order_by(User.created_at, User.email)
    )
    return list(result.scalars().all())


async def create_user(
    db: AsyncSession, organization_id: UUID, payload: UserCreateRequest
) -> User:
    email = payload.email.lower().strip()
    existing = await db.execute(select(User.id).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email.",
        )

    user = User(
        organization_id=organization_id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password.get_secret_value()),
        role=payload.role,
    )
    db.add(user)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email.",
        ) from exc

    await db.refresh(user)
    return user


async def get_organization_user(
    db: AsyncSession, organization_id: UUID, user_id: UUID
) -> User:
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        # 404 intencional: no se revela la existencia de usuarios de otra organización.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )
    return user


async def update_user(
    db: AsyncSession,
    organization_id: UUID,
    user_id: UUID,
    payload: UserUpdateRequest,
) -> User:
    user = await get_organization_user(db, organization_id, user_id)

    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active

    await db.commit()
    await db.refresh(user)
    return user
