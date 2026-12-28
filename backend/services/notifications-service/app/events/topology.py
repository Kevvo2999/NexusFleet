"""Colas de Notificaciones en RabbitMQ (Sección 5 del documento de diseño).

    nexus.eventos ──orden.*, incidente.*──▶ nexus.notificaciones.eventos ──▶ consumidor
                                                 ▲                             │ fallo temporal
                                                 └── ....reintento.{1,10,60}s ◀┤
                                                                               │ sin reintentos
                                            nexus.notificaciones.eventos.dlq ◀─┘

Las colas de reintento no tienen consumidor: el mensaje espera su TTL y
RabbitMQ lo devuelve solo a la cola principal. Así la espera sobrevive a un
reinicio del servicio y no bloquea los demás avisos.
"""

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractQueue

from app.core.config import Settings

BINDINGS = ("orden.*", "incidente.*")


def retry_queue_name(settings: Settings, delay: int) -> str:
    return f"{settings.consumer_queue}.reintento.{delay}s"


def dlq_name(settings: Settings) -> str:
    return f"{settings.consumer_queue}.dlq"


async def declare_topology(channel: AbstractChannel, settings: Settings) -> AbstractQueue:
    exchange = await channel.declare_exchange(
        settings.events_exchange, aio_pika.ExchangeType.TOPIC, durable=True
    )
    dlx = await channel.declare_exchange(
        settings.dead_letter_exchange, aio_pika.ExchangeType.DIRECT, durable=True
    )
    dlq = await channel.declare_queue(
        dlq_name(settings), durable=True, arguments={"x-queue-type": "quorum"}
    )
    await dlq.bind(dlx, routing_key=dlq.name)

    # at-least-once: RabbitMQ no borra el mensaje de origen hasta que la cola de
    # destino lo confirma. Exige overflow=reject-publish.
    safe_transfer = {
        "x-queue-type": "quorum",
        "x-dead-letter-strategy": "at-least-once",
        "x-overflow": "reject-publish",
    }
    queue = await channel.declare_queue(
        settings.consumer_queue,
        durable=True,
        arguments={
            **safe_transfer,
            "x-delivery-limit": settings.consumer_delivery_limit,
            "x-dead-letter-exchange": settings.dead_letter_exchange,
            "x-dead-letter-routing-key": dlq.name,
        },
    )
    for routing_key in BINDINGS:
        await queue.bind(exchange, routing_key=routing_key)

    for delay in settings.retry_delays_seconds:
        await channel.declare_queue(
            retry_queue_name(settings, delay),
            durable=True,
            arguments={
                **safe_transfer,
                "x-message-ttl": delay * 1000,
                "x-dead-letter-exchange": "",  # exchange por defecto: directo a la cola
                "x-dead-letter-routing-key": settings.consumer_queue,
            },
        )
    return queue
