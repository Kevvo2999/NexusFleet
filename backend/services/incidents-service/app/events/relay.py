"""Publicador de la bandeja de salida (outbox relay).

Recorre los eventos pendientes en orden de reloj lógico y los publica. Un
evento solo se marca como publicado cuando el broker lo confirma; si RabbitMQ
no está disponible, los eventos esperan en la base de datos y se reintenta con
retroceso exponencial y jitter completo (Sección 3.5 del documento de diseño).

Entrega "al menos una vez": si el proceso cae entre el ACK del broker y el
COMMIT, el evento se publicará de nuevo; los consumidores deduplican por evt-.
Con varias réplicas, ``FOR UPDATE SKIP LOCKED`` evita que dos publiquen el mismo
lote a la vez.
"""

import asyncio
import logging
import random
from datetime import datetime, timezone
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.outbox import OutboxEvent

logger = logging.getLogger("app.events.relay")

BACKOFF_BASE_SECONDS = 0.5
BACKOFF_CAP_SECONDS = 30.0


class Publisher(Protocol):
    async def publish(self, envelope: dict) -> None: ...

    async def close(self) -> None: ...


class OutboxRelay:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        publisher: Publisher,
        *,
        batch_size: int = 100,
        poll_interval: float = 1.0,
    ) -> None:
        self._session_factory = session_factory
        self._publisher = publisher
        self._batch_size = batch_size
        self._poll_interval = poll_interval
        self._failures = 0
        self._stopped = asyncio.Event()

    async def publish_pending_once(self) -> int:
        """Publica un lote. Devuelve cuántos eventos quedaron confirmados."""
        published = 0
        async with self._session_factory() as session:
            statement = (
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.lamport, OutboxEvent.created_at)
                .limit(self._batch_size)
            )
            if session.get_bind().dialect.name == "postgresql":
                statement = statement.with_for_update(skip_locked=True)

            events = list((await session.execute(statement)).scalars().all())
            for event in events:
                try:
                    await self._publisher.publish(event.payload)
                except Exception as exc:  # noqa: BLE001 - se reintenta luego
                    event.attempts += 1
                    event.last_error = f"{type(exc).__name__}: {exc}"[:500]
                    await session.commit()
                    # Se detiene el lote para conservar el orden de publicación.
                    raise
                event.published_at = datetime.now(timezone.utc)
                event.attempts += 1
                event.last_error = None
                published += 1
            await session.commit()
        return published

    def _backoff(self) -> float:
        ceiling = min(BACKOFF_CAP_SECONDS, BACKOFF_BASE_SECONDS * 2**self._failures)
        return random.uniform(0, ceiling)  # jitter completo

    async def run(self) -> None:
        logger.info("Publicador de outbox iniciado", extra={"event": "outbox_relay_started"})
        while not self._stopped.is_set():
            delay = self._poll_interval
            try:
                count = await self.publish_pending_once()
                if self._failures:
                    logger.info(
                        "Broker disponible de nuevo",
                        extra={"event": "outbox_relay_recovered"},
                    )
                self._failures = 0
                if count:
                    logger.info(
                        "Eventos publicados",
                        extra={"event": "outbox_published", "count": count},
                    )
                    if count == self._batch_size:
                        delay = 0  # hay más pendientes
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                self._failures += 1
                delay = self._backoff()
                logger.warning(
                    "No se pudieron publicar eventos; se reintentará",
                    extra={
                        "event": "outbox_publish_failed",
                        "error_type": type(exc).__name__,
                        "retry_in_s": round(delay, 2),
                    },
                )
            try:
                await asyncio.wait_for(self._stopped.wait(), timeout=delay)
            except asyncio.TimeoutError:
                pass

    async def stop(self) -> None:
        self._stopped.set()
        await self._publisher.close()
