"""Endpoints de la organización del usuario autenticado."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.models import Organization, User
from app.schemas.organizations import OrganizationRead
from app.services import organization_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("/me", response_model=OrganizationRead)
async def read_my_organization(
    user: CurrentUser, db: DbSession
) -> Organization:
    return await organization_service.get_organization(db, user.organization_id)
