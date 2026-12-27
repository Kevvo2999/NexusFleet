"""Convierte un evento en avisos y envía los push pendientes.

Son dos transacciones, para que un fallo de FCM nunca pierda ni repita el aviso:
1. ``store_event``: inbox + avisos + un envío PENDING por dispositivo.
2. ``send_pending``: envía solo lo que falta. Un reintento del mismo evento
   salta el paso 1 (ya está en el inbox) y retoma aquí.
"""

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.events.clock import clock
from app.events.ids import new_id
from app.models import DeliveryStatus, Device, Notification, ProcessedEvent, PushDelivery
from app.push.sender import PermanentPushError, PushSender, TransientPushError
from app.services.messages import render

logger = logging.getLogger("app.notifier")

UNSENT = (DeliveryStatus.PENDING, DeliveryStatus.FAILED)


async def store_event(
    session_factory: async_sessionmaker[AsyncSession], envelope: dict[str, Any]
) -> int:
    """Guarda los avisos del evento. Devuelve cuántos creó (0 si es duplicado)."""
    event_id, event_type = envelope["id"], envelope["type"]
    if "lc" in envelope:
        clock.observe(int(envelope["lc"]))  # regla de recepción de Lamport

    async with session_factory() as session:
        session.add(ProcessedEvent(event_id=event_id, event_type=event_type))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            logger.info(
                "Evento ya registrado: no se repite el aviso",
                extra={"event": "event_duplicate", "event_id": event_id, "event_type": event_type},
            )
            return 0

        created = 0
        data = envelope.get("data") or {}
        if event_type.startswith("orden."):
            actor = str(data.get("changed_by") or data.get("created_by") or "")
            organizations = {str(data["requester_org_id"]), str(data["provider_org_id"])}
            for org in sorted(organizations):
                text = render(event_type, data, org)
                if text is None:
                    continue
                notification = Notification(
                    id=new_id("ntf"),
                    organization_id=org,
                    event_id=event_id,
                    event_type=event_type,
                    entity_id=str(data["order_id"]),
                    entity_version=int(envelope["entityversion"]),
                    title=text[0],
                    body=text[1],
                )
                session.add(notification)
                await session.flush()
                created += 1
                # El push no se envía a quien hizo el cambio: ya lo sabe.
                devices = await session.scalars(
                    select(Device.id).where(Device.organization_id == org, Device.user_id != actor)
                )
                session.add_all(
                    PushDelivery(
                        notification_id=notification.id, device_id=device_id, event_id=event_id
                    )
                    for device_id in devices
                )
        await session.commit()
        return created


async def send_pending(
    session_factory: async_sessionmaker[AsyncSession], sender: PushSender, event_id: str
) -> bool:
    """Envía los push que faltan. Devuelve False si alguno debe reintentarse."""
    complete = True
    async with session_factory() as session:
        # El bloqueo hace esperar a otra réplica que procese el mismo evento.
        deliveries = (
            await session.scalars(
                select(PushDelivery)
                .where(PushDelivery.event_id == event_id, PushDelivery.status.in_(UNSENT))
                .order_by(PushDelivery.notification_id, PushDelivery.device_id)
                .with_for_update()
            )
        ).all()
        for delivery in deliveries:
            device = await session.get(Device, delivery.device_id)
            notification = await session.get(Notification, delivery.notification_id)
            delivery.updated_at = datetime.now(timezone.utc)
            # El usuario pudo cerrar sesión o cambiar de empresa mientras tanto.
            if device is None or device.organization_id != notification.organization_id:
                delivery.status = DeliveryStatus.DISCARDED
                delivery.last_error = "DEVICE_REMOVED"
                continue
            delivery.attempts += 1
            try:
                delivery.status = await sender.send(device.token, notification, delivery.attempts)
                delivery.last_error = None
            except PermanentPushError as exc:
                delivery.status = DeliveryStatus.DISCARDED
                delivery.last_error = str(exc)[:120]
                if exc.unregistered:
                    await session.delete(device)
            except TransientPushError as exc:
                delivery.status = DeliveryStatus.PENDING
                delivery.last_error = str(exc)[:120]
                complete = False
        await session.commit()
    return complete


async def mark_failed(session_factory: async_sessionmaker[AsyncSession], event_id: str) -> None:
    """Reintentos agotados: los envíos que faltaban quedan como FAILED."""
    async with session_factory() as session:
        await session.execute(
            update(PushDelivery)
            .where(
                PushDelivery.event_id == event_id, PushDelivery.status == DeliveryStatus.PENDING
            )
            .values(status=DeliveryStatus.FAILED, updated_at=datetime.now(timezone.utc))
        )
        await session.commit()
