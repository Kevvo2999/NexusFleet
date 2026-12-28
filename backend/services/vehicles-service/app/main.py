"""Punto de entrada del microservicio de vehículos."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.clients import UsersInternalClient
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.events.consumer import EventConsumer
from app.events.outbox import restore_clock
from app.events.publisher import RabbitPublisher
from app.events.relay import OutboxRelay
from app.routers import health, internal, vehicles
from app.services.branch_backfill import run_backfill

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Iniciando vehicles-service",
        extra={"event": "startup", "database": settings.db_name},
    )

    await wait_for_database()
    async with SessionLocal() as session:
        await restore_clock(session)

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

    consumer = None
    consumer_task = None
    if settings.rabbitmq_url:
        consumer = EventConsumer(settings, SessionLocal)
        consumer_task = asyncio.create_task(consumer.run(), name="event-consumer")

    users_client = UsersInternalClient(
        settings.users_service_url, settings.internal_timeout_seconds
    )
    app.state.users_client = users_client
    backfill_task = asyncio.create_task(
        run_backfill(SessionLocal, users_client), name="branch-backfill"
    )

    logger.info("vehicles-service listo", extra={"event": "ready"})

    try:
        yield
    finally:
        backfill_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await backfill_task
        await users_client.close()
        if consumer is not None and consumer_task is not None:
            await consumer.stop()
            consumer_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await consumer_task
        if relay is not None and relay_task is not None:
            await relay.stop()
            relay_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await relay_task
        await engine.dispose()
        logger.info("vehicles-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Vehicles Service",
    description="Gestión de vehículos y su historial de estados.",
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
app.include_router(vehicles.router, prefix="/v1")
app.include_router(internal.router)
