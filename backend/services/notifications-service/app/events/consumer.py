"""Consumidor de eventos de órdenes e incidentes para Notificaciones.

El ACK se envía solo después de guardar el resultado en notifications_db. Si
algo falla, el mensaje pasa a la cola de reintento que toca (1, 10 y 60 s) y,
agotados los intentos, a la ``.dlq``.
"""

import asyncio
import json
import logging
import random

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage, AbstractRobustConnection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.events.topology import declare_topology, retry_queue_name
from app.push.sender import PushSender
from app.services.notifier import mark_failed, send_pending, store_event

logger = logging.getLogger("app.consumer")

ATTEMPT_HEADER = "x-intento"


class EventConsumer:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        sender: PushSender,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._sender = sender
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractChannel | None = None
        self._stopped = asyncio.Event()

    async def _setup(self) -> None:
        self._connection = await aio_pika.connect_robust(self._settings.rabbitmq_url, timeout=5)
        try:
            self._channel = await self._connection.channel()
            await self._channel.set_qos(prefetch_count=self._settings.consumer_prefetch)
            queue = await declare_topology(self._channel, self._settings)
            await queue.consume(self.handle_message)
        except BaseException:
            await self._connection.close()
            raise
        logger.info("Consumidor de eventos listo", extra={"event": "consumer_ready"})

    async def handle_message(self, message: AbstractIncomingMessage) -> None:
        try:
            envelope = json.loads(message.body)
            if not (isinstance(envelope, dict) and envelope.get("id") and envelope.get("type")):
                raise ValueError("sobre incompleto")
        except ValueError:
            logger.error("Mensaje inválido enviado a la DLQ", extra={"event": "event_invalid"})
            await message.reject(requeue=False)
            return

        context = {"event_id": envelope["id"], "event_type": envelope["type"]}
        try:
            created = await store_event(self._session_factory, envelope)
            complete = await send_pending(self._session_factory, self._sender, envelope["id"])
        except (KeyError, TypeError, ValueError) as exc:
            # Datos incompletos: reintentarlo no lo arreglará.
            logger.error(
                "Evento con datos inválidos enviado a la DLQ",
                extra={"event": "event_invalid", "error_type": type(exc).__name__, **context},
            )
            await message.reject(requeue=False)
            return
        except Exception as exc:  # noqa: BLE001 - base de datos caída, etc.
            await self._retry_or_discard(message, context, type(exc).__name__)
            return

        if not complete:
            await self._retry_or_discard(message, context, "PushPending")
            return
        await message.ack()
        logger.info(
            "Evento notificado",
            extra={"event": "event_notified", "notifications": created, **context},
        )

    async def _retry_or_discard(
        self, message: AbstractIncomingMessage, context: dict[str, str], error_type: str
    ) -> None:
        attempt = int(message.headers.get(ATTEMPT_HEADER) or 0)
        delays = self._settings.retry_delays_seconds
        if attempt >= len(delays):
            try:
                await mark_failed(self._session_factory, context["event_id"])
            except Exception:  # noqa: BLE001 - el evento va a la .dlq de todos modos
                logger.exception("No se pudo marcar el envío como fallido", extra=context)
            await message.reject(requeue=False)
            logger.error(
                "Reintentos agotados: evento enviado a la DLQ",
                extra={"event": "event_dead_lettered", "error_type": error_type, **context},
            )
            return

        delay = delays[attempt]
        try:
            # Se espera la confirmación del broker antes del ACK: si algo falla
            # entre ambos pasos habrá un duplicado (inofensivo), nunca pérdida.
            await self._channel.default_exchange.publish(
                aio_pika.Message(
                    body=message.body,
                    content_type="application/json",
                    message_id=message.message_id,
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    headers={ATTEMPT_HEADER: attempt + 1},
                ),
                routing_key=retry_queue_name(self._settings, delay),
                timeout=5,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "No se pudo programar el reintento; se reentregará",
                extra={"event": "retry_failed", "error_type": type(exc).__name__, **context},
            )
            await message.nack(requeue=True)
            return
        await message.ack()
        logger.warning(
            "Fallo temporal: reintento programado",
            extra={
                "event": "event_retry",
                "error_type": error_type,
                "attempt": attempt + 1,
                "max_attempts": len(delays),
                "retry_in_seconds": delay,
                **context,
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
