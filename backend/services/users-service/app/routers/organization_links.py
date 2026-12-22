"""Endpoints de vínculos entre organizaciones."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, DbSession, require_roles
from app.models import OrganizationLink, User, UserRole
from app.schemas.links import OrganizationLinkCreateRequest, OrganizationLinkRead
from app.services import link_service

router = APIRouter(prefix="/organization-links", tags=["organization-links"])


@router.post(
    "",
    response_model=OrganizationLinkRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_link(
    payload: OrganizationLinkCreateRequest,
    db: DbSession,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> OrganizationLink:
    return await link_service.create_link(db, admin.organization_id, payload)


@router.get("", response_model=list[OrganizationLinkRead])
async def list_links(
    db: DbSession, user: CurrentUser
) -> list[OrganizationLink]:
    return await link_service.list_links(db, user.organization_id)
