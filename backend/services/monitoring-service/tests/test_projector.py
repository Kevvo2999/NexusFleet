"""Proyecciones, inbox (idempotencia) y orden por versión."""

from sqlalchemy import func, select

from app.events.clock import clock
from app.models import IncidentProjection, OrderProjection, ProcessedEvent, StateChange, VehicleProjection
from app.services.projector import process_event
from tests.helpers import (
    INCIDENT_ID,
    ORDER_ID,
    ORG_OTHER,
    ORG_RENT,
    ORG_WASH,
    VEHICLE_ID,
    incident_event,
    order_event,
    vehicle_event,
)


async def count(session_factory, model) -> int:
    async with session_factory() as s:
        return (await s.execute(select(func.count()).select_from(model))).scalar_one()


async def test_order_event_reaches_both_organizations(session_factory):
    messages = await process_event(session_factory, order_event(1, "PENDING"))

    assert sorted(m["org"] for m in messages) == sorted([ORG_RENT, ORG_WASH])
    assert messages[0]["seq"] < messages[1]["seq"]
    assert messages[0]["event"]["entity"] == "orden"
    async with session_factory() as s:
        projection = await s.get(OrderProjection, ORDER_ID)
        assert projection.status == "PENDING" and projection.version == 1


async def test_duplicate_event_is_processed_once(session_factory):
    event = order_event(1, "PENDING")

    first = await process_event(session_factory, event)
    second = await process_event(session_factory, event)

    assert len(first) == 2 and second == []
    assert await count(session_factory, ProcessedEvent) == 1
    assert await count(session_factory, StateChange) == 2


async def test_old_version_never_moves_state_backwards(session_factory):
    await process_event(session_factory, order_event(1, "PENDING"))
    await process_event(session_factory, order_event(3, "IN_PROGRESS", "ACCEPTED"))

    # Llega tarde el evento de la versión 2: se registra pero no se aplica.
    late = await process_event(session_factory, order_event(2, "ACCEPTED", "PENDING"))

    assert late == []
    async with session_factory() as s:
        projection = await s.get(OrderProjection, ORDER_ID)
        assert projection.status == "IN_PROGRESS" and projection.version == 3
    assert await count(session_factory, ProcessedEvent) == 3


async def test_vehicle_event_only_reaches_owner(session_factory):
    messages = await process_event(session_factory, vehicle_event(1, "AVAILABLE"))
    await process_event(session_factory, vehicle_event(2, "IN_SERVICE"))

    assert [m["org"] for m in messages] == [ORG_RENT]
    async with session_factory() as s:
        projection = await s.get(VehicleProjection, VEHICLE_ID)
        assert projection.status == "IN_SERVICE" and projection.version == 2


async def test_incident_reaches_owner_and_provider(session_factory):
    messages = await process_event(session_factory, incident_event(1, "REPORTED"))
    await process_event(session_factory, incident_event(3, "RESOLVED"))
    late = await process_event(session_factory, incident_event(2, "IN_REVIEW"))

    assert [m["org"] for m in messages] == [ORG_RENT, ORG_WASH] and late == []
    assert messages[0]["event"]["entity"] == "incidente"
    async with session_factory() as s:
        projection = await s.get(IncidentProjection, INCIDENT_ID)
        assert (projection.status, projection.version) == ("RESOLVED", 3)


async def test_assigned_workshop_also_sees_the_incident(session_factory):
    event = incident_event(2, "REPORTED", provider=None, workshop_org_id=ORG_OTHER)
    assert [m["org"] for m in await process_event(session_factory, event)] == [ORG_RENT, ORG_OTHER]


async def test_incident_without_order_only_reaches_owner(session_factory):
    messages = await process_event(session_factory, incident_event(1, "REPORTED", provider=None))
    assert [m["org"] for m in messages] == [ORG_RENT]


async def test_unknown_event_type_is_only_recorded(session_factory):
    event = order_event(1, "PENDING")
    event["type"] = "factura.emitida"

    assert await process_event(session_factory, event) == []
    assert await count(session_factory, ProcessedEvent) == 1
    assert await count(session_factory, StateChange) == 0


async def test_lamport_clock_advances_on_receive(session_factory):
    before = clock.value
    await process_event(session_factory, order_event(1, "PENDING", lc=before + 100))
    assert clock.value == before + 101


async def test_event_with_ids_without_prefix_updates_the_same_order(session_factory):
    """Un evento anterior a los prefijos puede seguir en la cola al actualizar."""
    await process_event(session_factory, order_event(1, "PENDING"))
    old = order_event(
        2, "ACCEPTED", "PENDING",
        order_id=ORDER_ID[4:], requester=ORG_RENT[4:], provider=ORG_WASH[4:],
    )
    messages = await process_event(session_factory, old)

    assert [m["org"] for m in messages] == [ORG_RENT, ORG_WASH]
    assert messages[0]["event"]["data"]["order_id"] == ORDER_ID
    assert await count(session_factory, OrderProjection) == 1
