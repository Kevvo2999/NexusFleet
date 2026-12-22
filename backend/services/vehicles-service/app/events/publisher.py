"""Publicación en RabbitMQ con confirmación del broker (publisher confirms).

- Exchange ``nexus.eventos`` de tipo topic, durable.
- Routing key = tipo de evento (``orden.creada``, ``vehiculo.estado-cambiado``…).
- Mensajes persistentes; ``publish`` solo retorna cuando el broker confirma.
- Cola de auditoría ``nexus.auditoria`` (quórum, Raft) enlazada a ``#``: conserva
  la traza completa de eventos (RF8) y permite verlos en el panel de RabbitMQ.
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

import aio_pika
from aio_pika.abc import AbstractRobustConnection

logger = logging.getLogger("app.events.publisher")

PUBLISH_TIMEOUT_SECONDS = 5.0


class RabbitPublisher:
    def __init__(self, url: str, exchange_name: str, audit_queue: str | None) -> None:
        self._url = url
        self._exchange_name = exchange_name
        self._audit_queue = audit_queue
        self._connection: AbstractRobustConnection | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    @property
    def connected(self) -> bool:
        return self._connection is not None and not self._connection.is_closed

    async def connect(self) -> None:
        if self.connected and self._exchange is not None:
            return
        self._connection = await aio_pika.connect_robust(self._url, timeout=5)
        channel = await self._connection.channel(publisher_confirms=True)
        self._exchange = await channel.declare_exchange(
            self._exchange_name, aio_pika.ExchangeType.TOPIC, durable=True
        )
        if self._audit_queue:
            queue = await channel.declare_queue(
                self._audit_queue,
                durable=True,
                arguments={"x-queue-type": "quorum"},
            )
            await queue.bind(self._exchange, routing_key="#")
        logger.info(
            "Conectado a RabbitMQ",
            extra={"event": "broker_connected", "exchange": self._exchange_name},
        )

    async def publish(self, envelope: dict[str, Any]) -> None:
        await self.connect()
        assert self._exchange is not None
        message = aio_pika.Message(
            body=json.dumps(envelope).encode("utf-8"),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            message_id=envelope["id"],
            correlation_id=envelope.get("cor"),
            type=envelope["type"],
            app_id=envelope.get("source"),
            timestamp=datetime.fromisoformat(envelope["time"]),
            headers={
                "org": envelope.get("org"),
                "lc": envelope.get("lc"),
                "entityversion": envelope.get("entityversion"),
            },
        )
        try:
            # Con publisher_confirms, esta llamada espera el ACK del broker.
            # El plazo evita quedarse bloqueado si el broker cae a mitad.
            await asyncio.wait_for(
                self._exchange.publish(message, routing_key=envelope["type"]),
                timeout=PUBLISH_TIMEOUT_SECONDS,
            )
        except Exception:
            # Se descarta la conexión para reconectar desde cero en el reintento.
            await self.close()
            raise

    async def close(self) -> None:
        if self._connection is not None and not self._connection.is_closed:
            try:
                await asyncio.wait_for(self._connection.close(), timeout=PUBLISH_TIMEOUT_SECONDS)
            except Exception:  # noqa: BLE001 - la conexión ya no es utilizable
                pass
        self._connection = None
        self._exchange = None
