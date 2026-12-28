"""Punto de entrada del API Gateway de NEXUS FLEET."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware
from app.routers import (
    demo,
    health,
    incidents_proxy,
    monitoring_proxy,
    notifications_proxy,
    realtime_proxy,
    services_proxy,
    users_proxy,
    vehicles_proxy,
)
from app.services.upstream import ServiceClient

configure_logging()
logger = logging.getLogger("app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Un cliente HTTP por servicio reutiliza conexiones internas.
    app.state.users_client = ServiceClient(
        base_url=settings.users_service_url,
        timeout=settings.request_timeout_seconds,
    )
    app.state.vehicles_client = ServiceClient(
        base_url=settings.vehicles_service_url,
        timeout=settings.request_timeout_seconds,
    )
    app.state.services_client = ServiceClient(
        base_url=settings.services_service_url,
        timeout=settings.request_timeout_seconds,
    )
    app.state.monitoring_client = ServiceClient(
        base_url=settings.monitoring_service_url,
        timeout=settings.request_timeout_seconds,
    )
    app.state.notifications_client = ServiceClient(
        base_url=settings.notifications_service_url,
        timeout=settings.request_timeout_seconds,
    )
    app.state.incidents_client = ServiceClient(
        base_url=settings.incidents_service_url,
        timeout=settings.request_timeout_seconds,
    )
    logger.info(
        "Gateway iniciado",
        extra={"event": "startup", "upstream": settings.users_service_url},
    )
    try:
        yield
    finally:
        await app.state.users_client.close()
        await app.state.vehicles_client.close()
        await app.state.services_client.close()
        await app.state.monitoring_client.close()
        await app.state.notifications_client.close()
        await app.state.incidents_client.close()
        logger.info("Gateway detenido", extra={"event": "shutdown"})


app = FastAPI(
    title="NEXUS FLEET - API Gateway",
    description="Punto de entrada HTTP para los microservicios de NEXUS FLEET.",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)
app.include_router(health.router)
app.include_router(users_proxy.router)
app.include_router(vehicles_proxy.router)
app.include_router(services_proxy.router)
app.include_router(monitoring_proxy.router)
app.include_router(notifications_proxy.router)
app.include_router(incidents_proxy.router)
app.include_router(realtime_proxy.router)
if settings.environment != "production":
    app.include_router(demo.router)
