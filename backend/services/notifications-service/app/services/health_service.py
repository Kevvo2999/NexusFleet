"""Comprobaciones de salud del servicio."""

import logging

from app.core.database import ping_database

logger = logging.getLogger("app.health")


async def database_is_up() -> bool:
    """Devuelve True si notifications_db responde en este momento."""
    try:
        await ping_database()
        return True
    except Exception as exc:
        logger.warning(
            "La base de datos no responde",
            extra={
                "event": "database_health_failed",
                "error_type": type(exc).__name__,
            },
        )
        return False
