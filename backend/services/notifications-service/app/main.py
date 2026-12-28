"""Punto de entrada del microservicio de notificaciones."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.events.consumer import EventConsumer
from app.push.sender import build_sender
from app.routers import devices, health, notifications

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando notifications-service", extra={"event": "startup", "database": settings.db_name})
    await wait_for_database()
    app.state.session_factory = SessionLocal
    sender = build_sender(settings)

    consumer = None
    consumer_task = None
    if settings.rabbitmq_url:
        consumer = EventConsumer(settings, SessionLocal, sender)
        consumer_task = asyncio.create_task(consumer.run(), name="event-consumer")
    else:
        logger.warning("Sin RabbitMQ: consumidor desactivado", extra={"event": "consumer_disabled"})

    logger.info("notifications-service listo", extra={"event": "ready"})
    try:
        yield
    finally:
        if consumer is not None and consumer_task is not None:
            await consumer.stop()
            consumer_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await consumer_task
        await sender.close()
        await engine.dispose()
        logger.info("notifications-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Notifications Service",
    description="Avisos por organización y envío push por Firebase Cloud Messaging.",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)
app.include_router(health.router)
app.include_router(notifications.router, prefix="/v1")
app.include_router(devices.router, prefix="/v1")
