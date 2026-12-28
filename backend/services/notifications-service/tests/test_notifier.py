"""Avisos por organización, inbox y envío push sin repeticiones."""

from sqlalchemy import func, select

from app.events.clock import clock
from app.models import DeliveryStatus, Device, Notification, ProcessedEvent, PushDelivery
from app.push.sender import SimulatedSender
from app.services.notifier import send_pending, store_event
from tests.helpers import (
    ORDER_ID,
    INCIDENT_ID,
    ORG_OTHER,
    ORG_RENT,
    ORG_WASH,
    USER,
    USER_2,
    incident_event,
    order_event,
)


class RecordingSender(SimulatedSender):
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, token, notification, attempt):
        result = await super().send(token, notification, attempt)
        self.sent.append(token)
        return result


async def add_device(session_factory, token, org=ORG_WASH, user=USER_2):
    async with session_factory() as s:
        s.add(Device(id=f"dev-{token}", token=token, platform="android", user_id=user, organization_id=org))
        await s.commit()


async def rows(session_factory, model):
    async with session_factory() as s:
        return (await s.scalars(select(model))).all()


async def test_each_organization_gets_its_own_text(session_factory):
    assert await store_event(session_factory, order_event(1, "PENDING")) == 2

    titles = {n.organization_id: n.title for n in await rows(session_factory, Notification)}
    assert titles == {
        ORG_RENT: "Solicitud de lavado enviada",
        ORG_WASH: "Nueva solicitud de lavado",
    }


async def test_status_change_text_includes_comment(session_factory):
    event = order_event(2, "REJECTED", "PENDING")
    event["data"]["comment"] = "Sin cupo hoy"
    await store_event(session_factory, event)

    notification = (await rows(session_factory, Notification))[0]
    assert notification.title == "Solicitud de lavado: Rechazada"
    assert "de Pendiente a Rechazada" in notification.body and "Sin cupo hoy" in notification.body


async def test_delivery_and_correction_notify_both_organizations(session_factory):
    for version, event_type in ((5, "orden.entregada"), (6, "orden.corregida")):
        event = order_event(version, "COMPLETED")
        event["type"] = event_type
        event["data"].update(plate="PBA-1234", reason="Color equivocado")
        await store_event(session_factory, event)

    found = await rows(session_factory, Notification)
    assert len(found) == 4
    assert {n.title for n in found} == {
        "Vehículo PBA-1234 entregado", f"Corrección en orden {ORDER_ID[-8:]}",
    }


async def test_incident_notifies_owner_and_provider(session_factory):
    assert await store_event(session_factory, incident_event(1, "REPORTED")) == 2

    notification = (await rows(session_factory, Notification))[0]
    assert notification.title == "Incidente en PBA-1234 (gravedad alta)"
    assert notification.entity_id == INCIDENT_ID


async def test_incident_status_change_and_evidence(session_factory):
    change = incident_event(
        2, "IN_REVIEW", provider=None, from_status="REPORTED", to_status="IN_REVIEW"
    )
    evidence = incident_event(3, "IN_REVIEW")
    evidence["type"] = "incidente.evidencia-agregada"

    assert await store_event(session_factory, change) == 1  # sin orden: solo la dueña
    assert await store_event(session_factory, evidence) == 0  # una foto no genera aviso
    assert (await rows(session_factory, Notification))[0].title == "Incidente en PBA-1234: En revisión"


async def test_assigned_workshop_gets_its_own_text(session_factory):
    event = incident_event(2, "REPORTED", provider=None, workshop_org_id=ORG_OTHER)
    event["type"] = "incidente.derivado"
    await store_event(session_factory, event)

    titles = {n.organization_id: n.title for n in await rows(session_factory, Notification)}
    assert titles == {
        ORG_RENT: "Incidente en PBA-1234 derivado al taller",
        ORG_OTHER: "Te derivaron un incidente: PBA-1234 (gravedad alta)",
    }


async def test_duplicate_event_does_not_repeat_notification_or_push(session_factory):
    await add_device(session_factory, "ok-1")
    event, sender = order_event(1, "PENDING"), RecordingSender()

    for expected in (2, 0):
        assert await store_event(session_factory, event) == expected
        assert await send_pending(session_factory, sender, event["id"])

    assert len(await rows(session_factory, Notification)) == 2
    assert sender.sent == ["ok-1"]


async def test_push_skips_actor_and_other_organizations(session_factory):
    await add_device(session_factory, "quien-lo-hizo", org=ORG_RENT, user=USER)
    await add_device(session_factory, "companero", org=ORG_RENT, user=USER_2)
    await add_device(session_factory, "ajeno", org=ORG_OTHER)
    event, sender = order_event(1, "PENDING", actor=USER), RecordingSender()

    await store_event(session_factory, event)
    await send_pending(session_factory, sender, event["id"])

    assert sender.sent == ["companero"]


async def test_retry_only_resends_what_is_missing(session_factory):
    await add_device(session_factory, "ok-1")
    await add_device(session_factory, "demo-falla-1-x")
    event, sender = order_event(1, "PENDING"), RecordingSender()
    await store_event(session_factory, event)

    assert await send_pending(session_factory, sender, event["id"]) is False
    assert await send_pending(session_factory, sender, event["id"]) is True

    assert sender.sent == ["ok-1", "demo-falla-1-x"]
    attempts = {d.device_id: d.attempts for d in await rows(session_factory, PushDelivery)}
    assert attempts == {"dev-ok-1": 1, "dev-demo-falla-1-x": 2}


async def test_unregistered_token_removes_device(session_factory):
    await add_device(session_factory, "demo-baja-x")
    event = order_event(1, "PENDING")
    await store_event(session_factory, event)

    assert await send_pending(session_factory, SimulatedSender(), event["id"]) is True
    assert await rows(session_factory, Device) == []
    delivery = (await rows(session_factory, PushDelivery))[0]
    assert (delivery.status, delivery.last_error) == (DeliveryStatus.DISCARDED, "UNREGISTERED")


async def test_device_that_changed_organization_gets_no_late_push(session_factory):
    await add_device(session_factory, "ok-1")
    event, sender = order_event(1, "PENDING"), RecordingSender()
    await store_event(session_factory, event)
    async with session_factory() as s:
        (await s.get(Device, "dev-ok-1")).organization_id = ORG_OTHER
        await s.commit()

    assert await send_pending(session_factory, sender, event["id"]) is True
    assert sender.sent == []


async def test_unknown_event_is_only_recorded_and_clock_advances(session_factory):
    event = order_event(1, "PENDING", lc=clock.value + 100)
    event["type"] = "orden.archivada"

    assert await store_event(session_factory, event) == 0
    async with session_factory() as s:
        assert await s.scalar(select(func.count()).select_from(ProcessedEvent)) == 1
    assert clock.value == event["lc"] + 1


async def test_event_with_ids_without_prefix_reaches_the_same_organizations(session_factory):
    """Un evento anterior a los prefijos puede seguir en la cola al actualizar."""
    old = order_event(1, "PENDING", order_id=ORDER_ID[4:], requester=ORG_RENT[4:], provider=ORG_WASH[4:])
    await store_event(session_factory, old)

    stored = await rows(session_factory, Notification)
    assert {n.organization_id for n in stored} == {ORG_RENT, ORG_WASH}
    assert {n.entity_id for n in stored} == {ORDER_ID}
