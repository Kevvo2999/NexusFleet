"""Proxy de /api/monitoring/* hacia monitoring-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.routers.proxy_common import forward_protected
from app.services.upstream import FORWARDED_METHODS

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_monitoring(path: str, request: Request) -> Response:
    """Instantánea y cambios de la organización; requieren access token."""
    return await forward_protected(
        request,
        path,
        request.app.state.monitoring_client,
        service="monitoring",
    )
