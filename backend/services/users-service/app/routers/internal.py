"""Endpoints internos usados por otros microservicios.

No se exponen a través del gateway; solo son accesibles desde ``nexus-network``.
"""


from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import DbSession
from app.models import Organization, User
from app.schemas.ids import OrgId
from app.schemas.internal import LinkCheckResponse, NamesRequest, NamesResponse
from app.services import link_service

router = APIRouter(prefix="/internal", tags=["internal"])


@router.get(
    "/organization-links/check",
    response_model=LinkCheckResponse,
    summary="Comprueba un vínculo ACTIVE entre dos organizaciones",
)
async def check_organization_link(
    requester: OrgId,
    provider: OrgId,
    db: DbSession,
) -> LinkCheckResponse:
    linked = await link_service.has_active_link(db, requester, provider)
    return LinkCheckResponse(linked=linked)


@router.post("/names", response_model=NamesResponse, summary="Nombres de empresas y usuarios")
async def get_names(payload: NamesRequest, db: DbSession) -> NamesResponse:
    """Los ids que no existen se omiten de la respuesta."""
    organizations = await db.execute(
        select(Organization.id, Organization.name).where(
            Organization.id.in_(payload.organization_ids)
        )
    )
    users = await db.execute(
        select(User.id, User.full_name).where(User.id.in_(payload.user_ids))
    )
    return NamesResponse(
        organizations=dict(organizations.tuples().all()), users=dict(users.tuples().all())
    )
