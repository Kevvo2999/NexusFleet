"""Dependencias compartidas: sesión de base de datos, identidad y clientes."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients import UsersInternalClient, VehiclesInternalClient
from app.core.database import SessionLocal
from app.events.ids import parse_id
from app.models import UserRole
from app.storage import SignatureStorage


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


def require_roles(*roles: UserRole) -> Callable[..., Identity]:
    """Genera una dependencia que exige uno de los roles indicados."""

    async def dependency(identity: CurrentIdentity) -> Identity:
        if identity.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para esta operación.",
            )
        return identity

    return dependency


def get_users_client(request: Request) -> UsersInternalClient:
    return request.app.state.users_client


def get_vehicles_client(request: Request) -> VehiclesInternalClient:
    return request.app.state.vehicles_client


def get_storage(request: Request) -> SignatureStorage:
    return request.app.state.storage


StorageDep = Annotated[SignatureStorage, Depends(get_storage)]
UsersClientDep = Annotated[UsersInternalClient, Depends(get_users_client)]
VehiclesClientDep = Annotated[VehiclesInternalClient, Depends(get_vehicles_client)]
