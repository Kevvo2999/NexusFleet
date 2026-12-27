"""Crea notifications_db si aún no existe (idempotente)."""

import asyncio

import asyncpg

from app.core.config import get_settings


async def main() -> None:
    settings = get_settings()
    for attempt in range(settings.db_connect_retries):
        try:
            connection = await asyncpg.connect(
                host=settings.db_host,
                port=settings.db_port,
                user=settings.db_user,
                password=settings.db_password.get_secret_value(),
                database="postgres",
            )
            break
        except (OSError, asyncpg.PostgresError):
            if attempt == settings.db_connect_retries - 1:
                raise
            await asyncio.sleep(settings.db_connect_retry_delay_seconds)
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", settings.db_name
        )
        if not exists:
            # El nombre viene de la configuración, no del usuario.
            await connection.execute(f'CREATE DATABASE "{settings.db_name}"')
            print(f"Base de datos {settings.db_name} creada")
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
