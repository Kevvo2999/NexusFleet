"""Proxy de /api/services/* hacia services-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.routers.proxy_common import forward_protected
from app.services.upstream import FORWARDED_METHODS

router = APIRouter(prefix="/api/services", tags=["services"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_services(path: str, request: Request) -> Response:
    """Todas las rutas de solicitudes requieren un access token válido."""
    return await forward_protected(
        request,
        path,
        request.app.state.services_client,
        service="services",
    )
