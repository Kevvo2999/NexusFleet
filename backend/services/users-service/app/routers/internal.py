"""Endpoints internos usados por otros microservicios.

No se exponen a través del gateway; solo son accesibles desde ``nexus-network``.
"""

from uuid import UUID

from fastapi import APIRouter

from app.core.deps import DbSession
from app.schemas.internal import LinkCheckResponse
from app.services import link_service

router = APIRouter(prefix="/internal", tags=["internal"])


@router.get(
    "/organization-links/check",
    response_model=LinkCheckResponse,
    summary="Comprueba un vínculo ACTIVE entre dos organizaciones",
)
async def check_organization_link(
    requester: UUID,
    provider: UUID,
    db: DbSession,
) -> LinkCheckResponse:
    linked = await link_service.has_active_link(db, requester, provider)
    return LinkCheckResponse(linked=linked)
