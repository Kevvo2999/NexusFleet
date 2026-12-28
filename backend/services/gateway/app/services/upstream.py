"""Cliente HTTP genérico y reenvío de peticiones a los microservicios."""

import logging
from collections.abc import Iterable

import httpx
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.security import IDENTITY_HEADERS, UserClaims

logger = logging.getLogger("app.upstream")

# Cabeceras que pertenecen a un solo salto y no deben reenviarse.
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "accept-encoding",
    "content-encoding",
}

FORWARDED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]

SERVICE_LABELS = {
    "users": "servicio de usuarios",
    "vehicles": "servicio de vehículos",
    "services": "servicio de solicitudes",
    "monitoring": "servicio de monitoreo",
    "notifications": "servicio de notificaciones",
    "incidents": "servicio de incidentes",
}


class ServiceClient:
    """Envoltorio de httpx para hablar con un microservicio interno."""

    def __init__(self, base_url: str, timeout: float) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_health(self, request_id: str) -> httpx.Response:
        return await self._client.get(
            "/health",
            headers={"X-Request-ID": request_id},
        )

    async def forward(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        query: Iterable[tuple[str, str]],
        body: bytes,
    ) -> httpx.Response:
        return await self._client.request(
            method,
            path,
            headers=headers,
            params=list(query),
            content=body,
        )


def error_response(status_code: int, detail: str, request_id: str) -> JSONResponse:
    """Respuesta de error uniforme cuando el servicio destino no responde."""
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "request_id": request_id},
    )


def is_internal_path(path: str) -> bool:
    """True para cualquier ruta /internal/*, que nunca se expone al exterior."""
    normalized = path.strip("/")
    return normalized == "internal" or normalized.startswith("internal/")


async def forward_to_service(
    request: Request,
    client: ServiceClient,
    path: str,
    identity: UserClaims | None = None,
    *,
    service: str = "users",
) -> Response:
    """Reenvía la petición actual conservando el request-id.

    Las cabeceras de identidad que envíe el cliente se descartan siempre. Solo
    se añaden las que proceden de un JWT validado por el gateway.
    """
    request_id = getattr(request.state, "request_id", "-")

    blocked_headers = HOP_BY_HOP_HEADERS | {name.lower() for name in IDENTITY_HEADERS}
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in blocked_headers
    }
    headers["X-Request-ID"] = request_id

    if identity is not None:
        headers["X-User-Id"] = identity.user_id
        headers["X-Org-Id"] = identity.organization_id
        headers["X-User-Role"] = identity.role

    body = await request.body()
    target = f"/{path}" if path else "/"

    try:
        upstream = await client.forward(
            method=request.method,
            path=target,
            headers=headers,
            query=request.query_params.multi_items(),
            body=body,
        )
    except httpx.TimeoutException:
        logger.warning(
            "El servicio interno no respondió a tiempo",
            extra={
                "event": "upstream_timeout",
                "upstream": service,
                "target": target,
            },
        )
        return error_response(
            503,
            f"El {SERVICE_LABELS.get(service, service)} no respondió a tiempo.",
            request_id,
        )
    except httpx.HTTPError:
        logger.warning(
            "El servicio interno no está disponible",
            extra={
                "event": "upstream_unavailable",
                "upstream": service,
                "target": target,
            },
        )
        return error_response(
            503,
            f"El {SERVICE_LABELS.get(service, service)} no está disponible.",
            request_id,
        )

    response_headers = {
        key: value
        for key, value in upstream.headers.items()
        if key.lower() not in HOP_BY_HOP_HEADERS
    }
    response_headers["X-Request-ID"] = request_id

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
    )
