"""Endpoints internos usados por otros microservicios.

No se exponen a través del gateway; solo son accesibles desde ``nexus-network``.
"""


from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import DbSession
from app.models import Branch, Organization, User
from app.schemas.branches import BranchRead, BranchResolveRequest
from app.schemas.ids import BranchId, OrgId
from app.schemas.internal import LinkCheckResponse, NamesRequest, NamesResponse
from app.services import branch_service, link_service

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


@router.get("/branches/{branch_id}", response_model=BranchRead)
async def get_branch(branch_id: BranchId, organization_id: OrgId, db: DbSession) -> Branch:
    """404 si la sucursal no pertenece a esa organización."""
    return await branch_service.get_branch(db, organization_id, branch_id)


@router.post(
    "/branches/resolve",
    response_model=BranchRead,
    summary="Sucursal con ese nombre; se crea si no existe",
)
async def resolve_branch(payload: BranchResolveRequest, db: DbSession) -> Branch:
    return await branch_service.resolve_branch(db, payload.organization_id, payload.name)
