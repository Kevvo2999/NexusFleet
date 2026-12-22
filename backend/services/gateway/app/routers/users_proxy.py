"""Proxy de /api/users/* hacia users-service."""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.core.security import AuthError, authenticate, is_public
from app.services.upstream import (
    FORWARDED_METHODS,
    error_response,
    forward_to_service,
    is_internal_path,
)

router = APIRouter(prefix="/api/users", tags=["users"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy_users(path: str, request: Request) -> Response:
    """Valida el JWT y reenvía la petición al microservicio de usuarios."""
    request_id = getattr(request.state, "request_id", "-")

    # /internal/* nunca se expone, ni siquiera con un token válido.
    if is_internal_path(path):
        return error_response(404, "No encontrado.", request_id)

    if is_public(request.method, path):
        return await forward_to_service(
            request,
            request.app.state.users_client,
            path,
            service="users",
        )

    identity = None
    try:
        identity = authenticate(request.headers.get("Authorization"))
    except AuthError as exc:
        return error_response(401, str(exc), request_id)

    return await forward_to_service(
        request,
        request.app.state.users_client,
        path,
        identity,
        service="users",
    )
