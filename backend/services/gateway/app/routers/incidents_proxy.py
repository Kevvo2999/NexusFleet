"""Proxy de /api/incidents/* hacia incidents-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.routers.proxy_common import forward_protected
from app.services.upstream import FORWARDED_METHODS

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_incidents(path: str, request: Request) -> Response:
    """Incidentes y evidencias de la organización; requieren access token."""
    return await forward_protected(
        request,
        path,
        request.app.state.incidents_client,
        service="incidents",
    )
