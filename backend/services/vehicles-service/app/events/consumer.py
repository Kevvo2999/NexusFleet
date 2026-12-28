"""Consumidor de eventos de incidentes para Vehículos (saga coreografiada).

Un incidente grave bloquea la disponibilidad del vehículo hasta que se cierra.
El ACK se envía solo después de confirmar la transacción; tras
``x-delivery-limit`` fallos el mensaje va a ``nexus.vehiculos.incidentes.dlq``.
"""

import asyncio
import json
import logging
import random

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustConnection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.services.block_service import process_incident_event

logger = logging.getLogger("app.consumer")

BINDING = "incidente.*"


class EventConsumer:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._connection: AbstractRobustConnection | None = None
        self._stopped = asyncio.Event()

    async def _setup(self) -> None:
        s = self._settings
        self._connection = await aio_pika.connect_robust(s.rabbitmq_url, timeout=5)
        channel = await self._connection.channel()
        await channel.set_qos(prefetch_count=s.consumer_prefetch)

        exchange = await channel.declare_exchange(
            s.events_exchange, aio_pika.ExchangeType.TOPIC, durable=True
        )
        dlx = await channel.declare_exchange(
            s.dead_letter_exchange, aio_pika.ExchangeType.DIRECT, durable=True
        )
        dlq_name = f"{s.consumer_queue}.dlq"
        dlq = await channel.declare_queue(
            dlq_name, durable=True, arguments={"x-queue-type": "quorum"}
        )
        await dlq.bind(dlx, routing_key=dlq_name)

        queue = await channel.declare_queue(
            s.consumer_queue,
            durable=True,
            arguments={
                "x-queue-type": "quorum",
                "x-delivery-limit": s.consumer_delivery_limit,
                "x-dead-letter-exchange": s.dead_letter_exchange,
                "x-dead-letter-routing-key": dlq_name,
            },
        )
        await queue.bind(exchange, routing_key=BINDING)
        await queue.consume(self.handle_message)
        logger.info("Consumidor de eventos listo", extra={"event": "consumer_ready"})

    async def handle_message(self, message: AbstractIncomingMessage) -> None:
        try:
            envelope = json.loads(message.body)
            assert isinstance(envelope, dict) and "id" in envelope and "type" in envelope
        except (ValueError, AssertionError):
            # Mensaje malformado: reintentarlo no lo arreglará.
            logger.error("Mensaje inválido enviado a la DLQ", extra={"event": "event_invalid"})
            await message.reject(requeue=False)
            return

        try:
            await process_incident_event(self._session_factory, envelope)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Fallo al procesar el evento; se reentregará",
                extra={
                    "event": "event_failed",
                    "event_id": envelope.get("id"),
                    "error_type": type(exc).__name__,
                },
            )
            await message.nack(requeue=True)
            return

        await message.ack()

    async def run(self) -> None:
        """Conecta con reintentos; la conexión robusta se recupera sola después."""
        attempt = 0
        while not self._stopped.is_set():
            try:
                await self._setup()
                break
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                attempt += 1
                delay = random.uniform(0, min(30.0, 0.5 * 2**attempt))
                logger.warning(
                    "RabbitMQ no disponible; se reintenta la conexión",
                    extra={"event": "consumer_connect_failed", "error_type": type(exc).__name__},
                )
                try:
                    await asyncio.wait_for(self._stopped.wait(), timeout=delay)
                except asyncio.TimeoutError:
                    pass
        await self._stopped.wait()

    async def stop(self) -> None:
        self._stopped.set()
        if self._connection is not None and not self._connection.is_closed:
            await self._connection.close()
