"""Endpoints de salud del gateway."""

import logging

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings

logger = logging.getLogger("app.health")
router = APIRouter(tags=["health"])

# Nombre público -> atributo del cliente en app.state.
UPSTREAMS = (
    ("users-service", "users_client"),
    ("vehicles-service", "vehicles_client"),
    ("services-service", "services_client"),
    ("monitoring-service", "monitoring_client"),
    ("notifications-service", "notifications_client"),
    ("incidents-service", "incidents_client"),
)


@router.get("/health", summary="Salud del gateway")
async def health(request: Request) -> dict:
    """Liveness del propio gateway; no consulta dependencias."""
    return {
        "status": "ok",
        "service": get_settings().service_name,
        "request_id": getattr(request.state, "request_id", "-"),
    }


@router.get("/v1/salud", summary="Estado de los servicios")
async def services_health(request: Request):
    """Consulta todos los microservicios y devuelve un estado agregado."""
    request_id = getattr(request.state, "request_id", "-")
    services: dict[str, dict] = {"gateway": {"status": "up"}}
    all_up = True

    for name, attribute in UPSTREAMS:
        client = getattr(request.app.state, attribute)
        try:
            upstream = await client.get_health(request_id)
        except httpx.HTTPError:
            services[name] = {"status": "down"}
            all_up = False
            logger.warning(
                "El servicio interno no está disponible",
                extra={"event": "upstream_unavailable", "upstream": name},
            )
            continue

        if upstream.status_code == 200:
            services[name] = {
                "status": "up",
                "details": upstream.json(),
            }
            continue

        services[name] = {
            "status": "degraded",
            "http_status": upstream.status_code,
        }
        all_up = False
        logger.warning(
            "El servicio interno reporta un estado degradado",
            extra={
                "event": "upstream_degraded",
                "upstream": name,
                "status_code": upstream.status_code,
            },
        )

    return JSONResponse(
        status_code=200 if all_up else 503,
        content={
            "status": "ok" if all_up else "degraded",
            "services": services,
            "request_id": request_id,
        },
    )
