"""Proxy de /api/vehicles/* hacia vehicles-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.routers.proxy_common import forward_protected
from app.services.upstream import FORWARDED_METHODS

router = APIRouter(prefix="/api/vehicles", tags=["vehicles"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_vehicles(path: str, request: Request) -> Response:
    """Todas las rutas de vehículos requieren un access token válido."""
    return await forward_protected(
        request,
        path,
        request.app.state.vehicles_client,
        service="vehicles",
    )
