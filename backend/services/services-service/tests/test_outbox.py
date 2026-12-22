"""Pruebas del patrón outbox en services-service.

Verifican que cada cambio de una orden deja su evento en la MISMA transacción,
que un fallo no deja eventos huérfanos y que el publicador conserva los
pendientes si el broker no responde.
"""

import re
from uuid import UUID

import pytest
from sqlalchemy import select

from app.clients import UpstreamError
from app.events.relay import OutboxRelay
from app.models import OutboxEvent, ServiceRequest
from tests.helpers import ORG_A, ORG_B, add_vehicle, create_request, transition

EVT_ID = re.compile(r"^evt-[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


async def outbox(session_factory) -> list[OutboxEvent]:
    async with session_factory() as session:
        result = await session.execute(select(OutboxEvent).order_by(OutboxEvent.lamport))
        return list(result.scalars().all())


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[dict] = []
        self.fail = False

    async def publish(self, envelope: dict) -> None:
        if self.fail:
            raise ConnectionError("RabbitMQ no disponible")
        self.published.append(envelope)

    async def close(self) -> None:
        return None


async def test_create_order_writes_event_with_envelope(client, upstreams, session_factory):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    assert created["version"] == 1
    events = await outbox(session_factory)
    assert len(events) == 1
    event = events[0]
    envelope = event.payload

    assert event.event_type == "orden.creada"
    assert event.published_at is None
    assert EVT_ID.match(envelope["id"])
    assert envelope["type"] == "orden.creada"
    assert envelope["source"] == "services-service"
    assert envelope["org"] == ORG_A
    assert envelope["entityversion"] == 1
    assert envelope["ins"].startswith("ins-")
    assert envelope["cor"].startswith("cor-")
    assert envelope["data"]["order_id"] == created["id"]
    assert envelope["data"]["provider_org_id"] == ORG_B
    assert envelope["data"]["status"] == "PENDING"


async def test_transitions_add_events_with_growing_version_and_lamport(
    client, upstreams, session_factory
):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    accepted = await transition(client, created["id"], "ACCEPTED")
    started = await transition(client, created["id"], "IN_PROGRESS")
    assert accepted.json()["version"] == 2
    assert started.json()["version"] == 3

    events = await outbox(session_factory)
    assert [e.event_type for e in events] == [
        "orden.creada",
        "orden.estado-cambiado",
        "orden.estado-cambiado",
    ]
    assert [e.aggregate_version for e in events] == [1, 2, 3]
    lamports = [e.lamport for e in events]
    assert lamports == sorted(lamports) and len(set(lamports)) == 3
    assert events[-1].payload["data"]["from_status"] == "ACCEPTED"
    assert events[-1].payload["data"]["to_status"] == "IN_PROGRESS"
    assert events[-1].payload["data"]["changed_by_org_id"] == ORG_B


async def test_failed_transition_leaves_no_event(client, upstreams, session_factory):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)
    await transition(client, created["id"], "ACCEPTED")

    upstreams.vehicles.error = UpstreamError("vehicles-service")
    response = await transition(client, created["id"], "IN_PROGRESS")

    assert response.status_code == 503
    events = await outbox(session_factory)
    assert len(events) == 2  # creada + aceptada; la fallida no dejó evento
    async with session_factory() as session:
        order = await session.get(ServiceRequest, UUID(created["id"]))
        assert order.version == 2


async def test_rejected_duplicate_order_leaves_no_event(client, upstreams, session_factory):
    vehicle_id = add_vehicle(upstreams)
    await create_request(client, vehicle_id=vehicle_id)

    duplicate = await client.post(
        "/requests",
        headers={"X-User-Id": "11111111-1111-1111-1111-111111111111", "X-Org-Id": ORG_A, "X-User-Role": "ADMIN"},
        json={"vehicle_id": vehicle_id, "provider_org_id": ORG_B, "type": "WASH"},
    )

    assert duplicate.status_code == 409
    assert len(await outbox(session_factory)) == 1


async def test_relay_publishes_pending_events_in_order(client, upstreams, session_factory):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)
    await transition(client, created["id"], "ACCEPTED")

    publisher = FakePublisher()
    relay = OutboxRelay(session_factory, publisher)

    assert await relay.publish_pending_once() == 2
    assert [e["type"] for e in publisher.published] == ["orden.creada", "orden.estado-cambiado"]
    assert all(e.published_at is not None for e in await outbox(session_factory))

    # Una segunda pasada no vuelve a publicar nada.
    assert await relay.publish_pending_once() == 0
    assert len(publisher.published) == 2


async def test_relay_keeps_events_when_broker_is_down(client, upstreams, session_factory):
    vehicle_id = add_vehicle(upstreams)
    await create_request(client, vehicle_id=vehicle_id)

    publisher = FakePublisher()
    publisher.fail = True
    relay = OutboxRelay(session_factory, publisher)

    with pytest.raises(ConnectionError):
        await relay.publish_pending_once()

    [event] = await outbox(session_factory)
    assert event.published_at is None
    assert event.attempts == 1
    assert "RabbitMQ no disponible" in event.last_error

    # Cuando el broker vuelve, el evento sale sin intervención manual.
    publisher.fail = False
    assert await relay.publish_pending_once() == 1
    [event] = await outbox(session_factory)
    assert event.published_at is not None
    assert event.last_error is None
