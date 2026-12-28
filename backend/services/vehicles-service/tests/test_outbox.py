"""Pruebas del patrón outbox en vehicles-service."""

from sqlalchemy import select

from app.events.ids import uuid7
from app.models import OutboxEvent
from tests.helpers import ORG_A, USER_B, identity_headers, vehicle_payload


async def outbox(session_factory) -> list[OutboxEvent]:
    async with session_factory() as session:
        result = await session.execute(select(OutboxEvent).order_by(OutboxEvent.lamport))
        return list(result.scalars().all())


async def create_vehicle(client, **overrides) -> dict:
    response = await client.post(
        "/v1/vehiculos", headers=identity_headers(), json=vehicle_payload(**overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_register_vehicle_writes_event(client, session_factory):
    vehicle = await create_vehicle(client)

    [event] = await outbox(session_factory)
    assert vehicle["version"] == 1
    assert event.event_type == "vehiculo.registrado"
    assert event.organization_id == ORG_A
    assert event.payload["data"]["plate"] == "ABC-123"
    assert event.payload["entityversion"] == 1


async def test_status_change_and_update_write_events(client, session_factory):
    vehicle = await create_vehicle(client)

    changed = await client.patch(
        f"/internal/vehicles/{vehicle['id']}/status",
        json={"status": "IN_SERVICE", "changed_by": USER_B},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["vehicle"]["version"] == 2

    edited = await client.patch(
        f"/v1/vehiculos/{vehicle['id']}", headers=identity_headers(), json={"branch": "Norte"}
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 3

    events = await outbox(session_factory)
    assert [e.event_type for e in events] == [
        "vehiculo.registrado",
        "vehiculo.estado-cambiado",
        "vehiculo.actualizado",
    ]
    assert events[1].payload["data"]["from_status"] == "AVAILABLE"
    assert events[1].payload["data"]["to_status"] == "IN_SERVICE"


async def test_same_status_does_not_emit_event(client, session_factory):
    vehicle = await create_vehicle(client)

    same = await client.patch(
        f"/internal/vehicles/{vehicle['id']}/status",
        json={"status": "AVAILABLE", "changed_by": USER_B},
    )

    assert same.status_code == 200
    assert len(await outbox(session_factory)) == 1


async def test_duplicate_plate_leaves_no_event(client, session_factory):
    await create_vehicle(client)
    duplicate = await client.post(
        "/v1/vehiculos", headers=identity_headers(), json=vehicle_payload()
    )

    assert duplicate.status_code == 409
    assert len(await outbox(session_factory)) == 1


def test_uuid7_is_version_7_and_time_ordered():
    first, second = uuid7(), uuid7()
    assert first.version == 7
    assert first.variant == "specified in RFC 4122"
    assert first.bytes[:6] <= second.bytes[:6]
