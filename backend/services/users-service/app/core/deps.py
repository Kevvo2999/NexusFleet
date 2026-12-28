"""Dependencias compartidas: sesión de base de datos, identidad y roles."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionLocal
from app.core.ids import parse_id
from app.models import Organization, User, UserRole


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class Identity:
    """Identidad inyectada por el gateway tras validar el JWT."""

    user_id: str
    organization_id: str
    role: UserRole


def get_identity(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_org_id: str | None = Header(default=None, alias="X-Org-Id"),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
) -> Identity:
    """Los servicios internos confían en las cabeceras del gateway."""
    if not x_user_id or not x_org_id or not x_user_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autenticado.",
        )

    try:
        return Identity(
            user_id=parse_id("usr", x_user_id),
            organization_id=parse_id("org", x_org_id),
            role=UserRole(x_user_role),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identidad inválida.",
        ) from exc


CurrentIdentity = Annotated[Identity, Depends(get_identity)]


async def get_current_user(identity: CurrentIdentity, db: DbSession) -> User:
    """Carga el usuario y valida que siga activo y pertenezca a su organización."""
    result = await db.execute(
        select(User)
        .join(Organization, Organization.id == User.organization_id)
        .where(
            User.id == identity.user_id,
            User.organization_id == identity.organization_id,
            User.is_active.is_(True),
            Organization.is_active.is_(True),
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no válido o inactivo.",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """Genera una dependencia que exige uno de los roles indicados."""

    async def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para esta operación.",
            )
        return user

    return dependency
