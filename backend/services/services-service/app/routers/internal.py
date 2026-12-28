"""Endpoints internos del services-service.

No se exponen a través del gateway; solo son accesibles desde ``nexus-network``.
"""


from fastapi import APIRouter

from app.core.deps import DbSession
from app.models import ServiceRequest
from app.schemas.ids import OrderId
from app.schemas.services import ServiceRequestRead
from app.services import service_request_service

router = APIRouter(prefix="/internal/requests", tags=["internal"])


@router.get("/{request_id}", response_model=ServiceRequestRead)
async def get_internal_request(request_id: OrderId, db: DbSession) -> ServiceRequest:
    """Devuelve una orden sin filtrar por organización (uso interno)."""
    return await service_request_service.get_internal_request(db, request_id)
