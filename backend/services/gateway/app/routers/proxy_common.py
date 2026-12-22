"""Utilidades compartidas por los proxies autenticados del gateway."""

from fastapi import Request
from starlette.responses import Response

from app.core.security import AuthError, authenticate
from app.services.upstream import (
    ServiceClient,
    error_response,
    forward_to_service,
    is_internal_path,
)


async def forward_protected(
    request: Request, path: str, client: ServiceClient, *, service: str
) -> Response:
    """Bloquea /internal/*, valida el JWT y reenvía al microservicio."""
    request_id = getattr(request.state, "request_id", "-")

    if is_internal_path(path):
        return error_response(404, "No encontrado.", request_id)

    try:
        identity = authenticate(request.headers.get("Authorization"))
    except AuthError as exc:
        return error_response(401, str(exc), request_id)

    return await forward_to_service(
        request, client, path, identity, service=service
    )
