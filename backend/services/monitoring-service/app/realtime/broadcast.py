"""Difusión de cambios entre réplicas de Monitoreo.

Con varias réplicas, cada evento de RabbitMQ lo consume UNA sola (consumidores
competidores), pero los clientes WebSocket están repartidos entre todas. Redis
pub/sub reparte el cambio a cada réplica, que lo entrega a sus propios clientes.
Redis no es fuente de verdad: si se pierde un mensaje, el cliente se pone al
día por seq al reconectar (AP/EL en la Tabla 14 del documento de diseño).
"""

import asyncio
import contextlib
import json
import logging
from typing import Any, Protocol

from app.realtime.manager import ConnectionManager

logger = logging.getLogger("app.broadcast")


class Broadcaster(Protocol):
    async def start(self) -> None: ...

    async def publish(self, message: dict[str, Any]) -> None: ...

    async def stop(self) -> None: ...


class LocalBroadcaster:
    """Difusión dentro del mismo proceso (una sola réplica o pruebas)."""

    def __init__(self, manager: ConnectionManager) -> None:
        self._manager = manager

    async def start(self) -> None:
        return None

    async def publish(self, message: dict[str, Any]) -> None:
        self._manager.dispatch(message)

    async def stop(self) -> None:
        return None


class RedisBroadcaster:
    def __init__(self, manager: ConnectionManager, url: str, channel: str) -> None:
        from redis import asyncio as redis_asyncio

        self._manager = manager
        self._channel = channel
        self._redis = redis_asyncio.from_url(url, decode_responses=True)
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._listen(), name="redis-broadcast")

    async def _listen(self) -> None:
        while True:
            try:
                pubsub = self._redis.pubsub()
                await pubsub.subscribe(self._channel)
                logger.info("Suscrito a Redis", extra={"event": "redis_subscribed"})
                async for item in pubsub.listen():
                    if item.get("type") == "message":
                        self._manager.dispatch(json.loads(item["data"]))
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - se reintenta la suscripción
                logger.warning(
                    "Redis no disponible; se reintenta",
                    extra={"event": "redis_unavailable", "error_type": type(exc).__name__},
                )
                await asyncio.sleep(2)

    async def publish(self, message: dict[str, Any]) -> None:
        try:
            await self._redis.publish(self._channel, json.dumps(message))
        except Exception as exc:  # noqa: BLE001
            # Degradación controlada: se entrega al menos a los clientes locales.
            logger.warning(
                "No se pudo difundir por Redis; entrega local",
                extra={"event": "redis_publish_failed", "error_type": type(exc).__name__},
            )
            self._manager.dispatch(message)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        await self._redis.aclose()
