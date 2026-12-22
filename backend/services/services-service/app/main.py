"""Punto de entrada del microservicio de solicitudes de servicio."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.clients import UsersInternalClient, VehiclesInternalClient
from app.core.config import get_settings
from app.core.database import engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.routers import health, requests

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.users_client = UsersInternalClient(
        base_url=settings.users_service_url,
        timeout=settings.internal_timeout_seconds,
    )
    app.state.vehicles_client = VehiclesInternalClient(
        base_url=settings.vehicles_service_url,
        timeout=settings.internal_timeout_seconds,
    )

    logger.info(
        "Iniciando services-service",
        extra={"event": "startup", "database": settings.db_name},
    )

    await wait_for_database()
    logger.info("services-service listo", extra={"event": "ready"})

    try:
        yield
    finally:
        await app.state.users_client.close()
        await app.state.vehicles_client.close()
        await engine.dispose()
        logger.info("services-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Services Service",
    description="Solicitudes de lavado y mantenimiento con máquina de estados.",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Devuelve errores de validación sin eco del valor recibido."""
    errors = [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", "Valor inválido."),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": errors, "request_id": request.state.request_id},
    )


app.include_router(health.router)
app.include_router(requests.router)
