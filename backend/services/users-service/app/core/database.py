"""Motor asíncrono de SQLAlchemy y verificación de users_db."""

import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.core.config import get_settings

logger = logging.getLogger("app.database")
settings = get_settings()

# La URL se arma con variables de entorno; las credenciales no se registran.
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def ping_database() -> None:
    """Ejecuta SELECT 1 para comprobar que PostgreSQL responde."""
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def wait_for_database() -> None:
    """Reintenta la conexión al arrancar, ya que PostgreSQL puede tardar."""
    for attempt in range(1, settings.db_connect_retries + 1):
        try:
            await ping_database()
            logger.info(
                "Conexión a la base de datos verificada",
                extra={
                    "event": "database_connected",
                    "database": settings.db_name,
                    "attempt": attempt,
                },
            )
            return
        except Exception as exc:
            logger.warning(
                "No se pudo conectar a la base de datos",
                extra={
                    "event": "database_connection_failed",
                    "database": settings.db_name,
                    "attempt": attempt,
                    "max_attempts": settings.db_connect_retries,
                    "error_type": type(exc).__name__,
                },
            )
            if attempt == settings.db_connect_retries:
                raise RuntimeError(
                    f"No se pudo conectar a la base de datos {settings.db_name}"
                ) from exc
            await asyncio.sleep(settings.db_connect_retry_delay_seconds)
