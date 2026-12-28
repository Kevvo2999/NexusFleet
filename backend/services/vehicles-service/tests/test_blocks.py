"""Un incidente grave bloquea la disponibilidad del vehículo hasta que se cierra."""


import pytest

from app.models import Vehicle
from app.services.block_service import process_incident_event
from tests.helpers import USER_B
from tests.test_outbox import create_vehicle, outbox


def event(vehicle, version, status, *, incident="inc-1", severity="CRITICAL"):
    return {
        "id": f"evt-{incident}-{version}",
        "type": "incidente.reportado",
        "entityversion": version,
        "lc": 50,
        "cor": "cor-prueba",
        "data": {
            "incident_id": incident,
            "vehicle_id": vehicle["id"],
            "severity": severity,
            "status": status,
            "changed_by": USER_B,
        },
    }


async def status_of(session_factory, vehicle) -> str:
    async with session_factory() as s:
        return (await s.get(Vehicle, vehicle["id"])).status.value


async def test_block_and_release_emit_events_with_same_correlation(client, session_factory):
    vehicle = await create_vehicle(client)

    await process_incident_event(session_factory, event(vehicle, 1, "REPORTED"))
    assert await status_of(session_factory, vehicle) == "OUT_OF_SERVICE"
    await process_incident_event(session_factory, event(vehicle, 2, "RESOLVED"))
    assert await status_of(session_factory, vehicle) == "OUT_OF_SERVICE"  # falta cerrarlo
    await process_incident_event(session_factory, event(vehicle, 3, "CLOSED"))
    assert await status_of(session_factory, vehicle) == "AVAILABLE"

    changes = [e for e in await outbox(session_factory) if e.event_type == "vehiculo.estado-cambiado"]
    assert len(changes) == 2 and changes[0].payload["cor"] == "cor-prueba"
    assert changes[0].lamport > 50


async def test_late_and_repeated_events_do_not_block_again(client, session_factory):
    vehicle = await create_vehicle(client)
    for version, status in ((3, "CLOSED"), (1, "REPORTED"), (3, "CLOSED")):
        await process_incident_event(session_factory, event(vehicle, version, status))
    assert await status_of(session_factory, vehicle) == "AVAILABLE"


@pytest.mark.parametrize("severity", ["LOW", "MEDIUM"])
async def test_minor_incidents_do_not_block(client, session_factory, severity):
    vehicle = await create_vehicle(client)
    await process_incident_event(session_factory, event(vehicle, 1, "REPORTED", severity=severity))
    assert await status_of(session_factory, vehicle) == "AVAILABLE"


async def test_vehicle_waits_for_every_open_incident(client, session_factory):
    vehicle = await create_vehicle(client)
    await process_incident_event(session_factory, event(vehicle, 1, "REPORTED"))
    await process_incident_event(session_factory, event(vehicle, 1, "REPORTED", incident="inc-2"))
    await process_incident_event(session_factory, event(vehicle, 2, "DISMISSED"))
    assert await status_of(session_factory, vehicle) == "OUT_OF_SERVICE"


async def test_finished_service_does_not_free_a_blocked_vehicle(client, session_factory):
    vehicle = await create_vehicle(client)
    path = f"/internal/vehicles/{vehicle['id']}/status"
    await client.patch(path, json={"status": "IN_SERVICE", "changed_by": USER_B})
    await process_incident_event(session_factory, event(vehicle, 1, "REPORTED"))
    assert await status_of(session_factory, vehicle) == "IN_SERVICE"

    done = await client.patch(path, json={"status": "AVAILABLE", "changed_by": USER_B})
    assert done.json()["vehicle"]["status"] == "OUT_OF_SERVICE"


async def test_event_with_ids_without_prefix_is_still_applied(client, session_factory):
    """Un evento anterior a los prefijos puede seguir en la cola al actualizar."""
    vehicle = await create_vehicle(client)
    old = event(vehicle, 1, "REPORTED")
    old["data"] |= {"vehicle_id": vehicle["id"].removeprefix("veh-"), "changed_by": USER_B[4:]}

    await process_incident_event(session_factory, old)

    assert await status_of(session_factory, vehicle) == "OUT_OF_SERVICE"
