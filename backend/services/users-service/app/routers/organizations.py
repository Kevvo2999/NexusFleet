"""Endpoints de la organización del usuario autenticado."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.models import Organization
from app.schemas.ids import OrgId
from app.schemas.organizations import OrganizationRead
from app.services import organization_service

router = APIRouter(prefix="/organizaciones", tags=["organizations"])


@router.get("/mia", response_model=OrganizationRead)
async def read_my_organization(
    user: CurrentUser, db: DbSession
) -> Organization:
    return await organization_service.get_organization(db, user.organization_id)


@router.get("/{organization_id}", response_model=OrganizationRead)
async def read_organization(
    organization_id: OrgId, user: CurrentUser, db: DbSession
) -> Organization:
    """La propia empresa o una vinculada con ella."""
    return await organization_service.get_visible_organization(
        db, user.organization_id, organization_id
    )
