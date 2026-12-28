"""API pública ``/v1/<recurso>`` (Tablas 19 y 20 del documento de diseño).

El primer segmento de la ruta decide el microservicio. La lista es cerrada: lo
que no aparece aquí, incluidas las rutas ``/internal/*``, no se expone.
"""

from fastapi import APIRouter, Request
from starlette.responses import Response

from app.core.security import AuthError, authenticate, is_public
from app.services.upstream import FORWARDED_METHODS, error_response, forward_to_service

RESOURCES = {
    "auth": "users",
    "usuarios": "users",
    "organizaciones": "users",
    "sucursales": "users",
    "vinculos": "users",
    "vehiculos": "vehicles",
    "ordenes": "services",
    "trabajadores": "services",
    "reportes": "services",
    "incidentes": "incidents",
    "notificaciones": "notifications",
    "dispositivos": "notifications",
    "monitoreo": "monitoring",
}

router = APIRouter(prefix="/v1", tags=["v1"])


@router.api_route("/{path:path}", methods=FORWARDED_METHODS)
async def proxy(path: str, request: Request) -> Response:
    """Valida el JWT y reenvía la petición al servicio dueño del recurso."""
    request_id = getattr(request.state, "request_id", "-")
    segments = path.split("/")
    service = RESOURCES.get(segments[0])

    # Con ".." se podría salir del recurso y alcanzar /internal/*.
    if service is None or not {".", ".."}.isdisjoint(segments):
        return error_response(404, "No encontrado.", request_id)

    identity = None
    if not is_public(request.method, path):
        try:
            identity = authenticate(request.headers.get("Authorization"))
        except AuthError as exc:
            return error_response(401, str(exc), request_id)

    client = getattr(request.app.state, f"{service}_client")
    return await forward_to_service(
        request, client, f"v1/{path}", identity, service=service
    )
