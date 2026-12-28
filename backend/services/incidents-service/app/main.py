"""Punto de entrada del microservicio de incidentes."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app import __version__
from app.clients import (
    OrdersInternalClient,
    UsersInternalClient,
    VehiclesInternalClient,
)
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.events.outbox import restore_clock
from app.events.publisher import RabbitPublisher
from app.events.relay import OutboxRelay
from app.routers import evidences, health, incidents
from app.storage import EvidenceStorage

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.users_client = UsersInternalClient(
        base_url=settings.users_service_url,
        timeout=settings.internal_timeout_seconds,
    )
    app.state.orders_client = OrdersInternalClient(
        base_url=settings.services_service_url,
        timeout=settings.internal_timeout_seconds,
    )
    app.state.vehicles_client = VehiclesInternalClient(
        base_url=settings.vehicles_service_url,
        timeout=settings.internal_timeout_seconds,
    )

    logger.info(
        "Iniciando incidents-service",
        extra={"event": "startup", "database": settings.db_name},
    )

    await wait_for_database()
    async with SessionLocal() as session:
        await restore_clock(session)

    app.state.storage = EvidenceStorage(settings)
    bucket_task = asyncio.create_task(app.state.storage.ensure_bucket(), name="ensure-bucket")

    relay_task = None
    relay = None
    if settings.outbox_relay_enabled and settings.rabbitmq_url:
        relay = OutboxRelay(
            SessionLocal,
            RabbitPublisher(
                settings.rabbitmq_url,
                settings.events_exchange,
                settings.events_audit_queue,
            ),
            batch_size=settings.outbox_batch_size,
            poll_interval=settings.outbox_poll_interval_seconds,
        )
        relay_task = asyncio.create_task(relay.run(), name="outbox-relay")
    else:
        logger.warning(
            "Publicador de outbox desactivado",
            extra={"event": "outbox_relay_disabled"},
        )

    logger.info("incidents-service listo", extra={"event": "ready"})

    try:
        yield
    finally:
        bucket_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await bucket_task
        if relay is not None and relay_task is not None:
            await relay.stop()
            relay_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await relay_task
        await app.state.users_client.close()
        await app.state.orders_client.close()
        await app.state.vehicles_client.close()
        await engine.dispose()
        logger.info("incidents-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Incidents Service",
    description="Reporte y seguimiento de incidentes, con evidencias en almacenamiento de objetos.",
    version=__version__,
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
app.include_router(incidents.router, prefix="/v1")
app.include_router(evidences.router, prefix="/v1")
