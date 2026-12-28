"""Punto de entrada del microservicio de monitoreo en tiempo real."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.database import SessionLocal, engine, wait_for_database
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.events.consumer import EventConsumer
from app.realtime.broadcast import LocalBroadcaster, RedisBroadcaster
from app.realtime.manager import ConnectionManager
from app.routers import health, monitoring, realtime

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando monitoring-service", extra={"event": "startup", "database": settings.db_name})
    await wait_for_database()

    app.state.session_factory = SessionLocal
    manager = ConnectionManager(queue_size=settings.ws_queue_size)
    app.state.connection_manager = manager

    if settings.redis_url:
        broadcaster = RedisBroadcaster(manager, settings.redis_url, settings.broadcast_channel)
    else:
        broadcaster = LocalBroadcaster(manager)
        logger.warning("Sin Redis: difusión solo local", extra={"event": "broadcast_local"})
    await broadcaster.start()
    app.state.broadcaster = broadcaster

    consumer = None
    consumer_task = None
    if settings.rabbitmq_url:
        consumer = EventConsumer(settings, SessionLocal, broadcaster)
        consumer_task = asyncio.create_task(consumer.run(), name="event-consumer")
    else:
        logger.warning("Sin RabbitMQ: consumidor desactivado", extra={"event": "consumer_disabled"})

    logger.info("monitoring-service listo", extra={"event": "ready"})
    try:
        yield
    finally:
        if consumer is not None and consumer_task is not None:
            await consumer.stop()
            consumer_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await consumer_task
        await broadcaster.stop()
        await engine.dispose()
        logger.info("monitoring-service detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - Monitoring Service",
    description="Proyecciones de lectura y difusión de cambios en tiempo real (WebSocket).",
    version="0.4.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)
app.include_router(health.router)
app.include_router(monitoring.router, prefix="/v1")
app.include_router(realtime.router)
