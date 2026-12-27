"""Endpoint GET /health del servicio de notificaciones."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.core.config import get_settings
from app.schemas.health import HealthResponse
from app.services import health_service

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Salud del servicio y de notifications_db",
)
async def health(request: Request):
    """Comprueba en vivo la conexión con notifications_db."""
    database_up = await health_service.database_is_up()
    payload = HealthResponse(
        status="ok" if database_up else "degraded",
        service=get_settings().service_name,
        version=__version__,
        database="up" if database_up else "down",
        request_id=getattr(request.state, "request_id", "-"),
        timestamp=datetime.now(timezone.utc),
    )

    if not database_up:
        return JSONResponse(status_code=503, content=payload.model_dump(mode="json"))

    return payload
