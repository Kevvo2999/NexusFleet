"""Dependencias: sesión de base de datos e identidad inyectada por el gateway."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.ids import parse_id

VALID_ROLES = {"ADMIN", "SUPERVISOR", "OPERATOR", "TECHNICIAN"}


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class Identity:
    user_id: str
    organization_id: str
    role: str


def parse_identity(user_id: str | None, org_id: str | None, role: str | None) -> Identity | None:
    if not user_id or not org_id or role not in VALID_ROLES:
        return None
    try:
        return Identity(parse_id("usr", user_id), parse_id("org", org_id), role)
    except ValueError:
        return None


def get_identity(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_org_id: str | None = Header(default=None, alias="X-Org-Id"),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
) -> Identity:
    identity = parse_identity(x_user_id, x_org_id, x_user_role)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No autenticado.")
    return identity


CurrentIdentity = Annotated[Identity, Depends(get_identity)]
