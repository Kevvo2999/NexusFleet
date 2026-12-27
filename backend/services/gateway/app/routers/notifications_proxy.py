"""Proxy de /api/notifications/* hacia notifications-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.routers.proxy_common import forward_protected
from app.services.upstream import FORWARDED_METHODS

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_notifications(path: str, request: Request) -> Response:
    """Avisos de la organización y dispositivos del usuario; requieren access token."""
    return await forward_protected(
        request,
        path,
        request.app.state.notifications_client,
        service="notifications",
    )
