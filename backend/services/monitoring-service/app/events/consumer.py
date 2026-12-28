"""Consumidor de eventos de RabbitMQ para Monitoreo.

Topología (Sección 5, Tabla 21 del documento de diseño):
- Cola ``nexus.monitoreo.eventos`` de quórum (Raft), enlazada a ``orden.*``,
  ``vehiculo.*`` e ``incidente.*`` del exchange ``nexus.eventos``.
- ``prefetch`` acotado (contrapresión).
- Confirmación manual: se hace ACK solo DESPUÉS de confirmar la transacción.
- Si el procesamiento falla, el mensaje se reentrega; tras ``x-delivery-limit``
  intentos, RabbitMQ lo envía a ``nexus.monitoreo.eventos.dlq`` para revisión.
"""

import asyncio
import json
import logging
import random

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustConnection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.realtime.broadcast import Broadcaster
from app.services.projector import process_event

logger = logging.getLogger("app.consumer")

BINDINGS = ("orden.*", "vehiculo.*", "incidente.*")


class EventConsumer:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        broadcaster: Broadcaster,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._broadcaster = broadcaster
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
        for routing_key in BINDINGS:
            await queue.bind(exchange, routing_key=routing_key)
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
            messages = await process_event(self._session_factory, envelope)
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

        # El estado ya está confirmado en monitoring_db: se difunde y se hace ACK.
        for item in messages:
            await self._broadcaster.publish(item)
        await message.ack()
        logger.info(
            "Evento proyectado",
            extra={
                "event": "event_projected",
                "event_id": envelope["id"],
                "event_type": envelope["type"],
                "organizations": len(messages),
            },
        )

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
