"""Punto de entrada del microservicio de usuarios."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.routers import (
    auth,
    branches,
    health,
    internal,
    me,
    organization_links,
    organizations,
    users,
)

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Iniciando users-service",
        extra={"event": "startup", "database": settings.db_name},
    )

    # Verificación obligatoria de users_db antes de aceptar tráfico.
    await wait_for_database()
    logger.info("users-service listo", extra={"event": "ready"})

    try:
        yield
    finally:
        await engine.dispose()
        logger.info("users-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Users Service",
    description="Gestión de organizaciones, usuarios y roles de NEXUS FLEET.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Devuelve errores de validación sin eco del valor recibido.

    Evita que contraseñas u otros datos sensibles aparezcan en la respuesta.
    """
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
app.include_router(auth.router, prefix="/v1")
app.include_router(me.router, prefix="/v1")
app.include_router(users.router, prefix="/v1")
app.include_router(organizations.router, prefix="/v1")
app.include_router(branches.router, prefix="/v1")
app.include_router(organization_links.router, prefix="/v1")
app.include_router(internal.router)
