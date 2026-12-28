"""Punto de entrada del microservicio de solicitudes de servicio."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.clients import UsersInternalClient, VehiclesInternalClient
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.events.outbox import restore_clock
from app.events.publisher import RabbitPublisher
from app.events.relay import OutboxRelay
from app.routers import health, internal, requests, work, workers
from app.storage import SignatureStorage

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

    app.state.storage = SignatureStorage(settings)

    logger.info(
        "Iniciando services-service",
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

    logger.info("services-service listo", extra={"event": "ready"})

    try:
        yield
    finally:
        if relay is not None and relay_task is not None:
            await relay.stop()
            relay_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await relay_task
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
app.include_router(requests.router, prefix="/v1")
app.include_router(work.router, prefix="/v1")
app.include_router(workers.router, prefix="/v1")
app.include_router(internal.router)
