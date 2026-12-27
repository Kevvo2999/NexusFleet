"""Devuelve los mensajes de la .dlq a la cola principal, ya corregida la causa.

Uso: docker exec nexus-notifications-service python -m app.events.redrive
"""

import asyncio

import aio_pika

from app.core.config import get_settings
from app.events.topology import declare_topology, dlq_name


async def main() -> None:
    settings = get_settings()
    connection = await aio_pika.connect(settings.rabbitmq_url, timeout=5)
    async with connection:
        channel = await connection.channel()
        await declare_topology(channel, settings)
        dlq = await channel.get_queue(dlq_name(settings))
        # Solo los que hay ahora: si alguno vuelve a fallar no se entra en bucle.
        total = dlq.declaration_result.message_count or 0
        moved = 0
        for _ in range(total):
            message = await dlq.get(fail=False)
            if message is None:
                break
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=message.body,
                    content_type="application/json",
                    message_id=message.message_id,
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                ),
                routing_key=settings.consumer_queue,
                timeout=5,
            )
            await message.ack()
            moved += 1
    print(f"Mensajes devueltos a {settings.consumer_queue}: {moved}")


if __name__ == "__main__":
    asyncio.run(main())
