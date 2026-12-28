"""Reporte, permisos, máquina de estados, idempotencia y eventos."""

import pytest
from sqlalchemy import func, select

from app.models import Incident, OutboxEvent
from tests.helpers import (
    ORDER_ID,
    ORG_OTHER,
    ORG_RENT,
    ORG_WASH,
    OTHER_VEHICLE_ID,
    create,
    headers,
    move,
    report,
)


async def outbox(session_factory) -> list[dict]:
    async with session_factory() as s:
        rows = await s.scalars(select(OutboxEvent).order_by(OutboxEvent.lamport))
        return [row.payload for row in rows]


async def test_owner_reports_without_order(client, session_factory):
    incident = await create(client)

    assert incident["id"].startswith("inc-") and incident["status"] == "REPORTED"
    assert incident["plate"] == "PBA-1234" and incident["provider_org_id"] is None
    [event] = await outbox(session_factory)
    assert event["type"] == "incidente.reportado" and event["entityversion"] == 1
    assert event["org"] == ORG_RENT and event["data"]["incident_id"] == incident["id"]


async def test_provider_reports_through_its_order_and_owner_sees_it(client):
    incident = await create(client, org=ORG_WASH, order_id=ORDER_ID)

    assert (incident["owner_org_id"], incident["reported_by_org_id"]) == (ORG_RENT, ORG_WASH)
    for org, status in ((ORG_RENT, 200), (ORG_WASH, 200), (ORG_OTHER, 404)):
        response = await client.get(f"/v1/incidentes/{incident['id']}", headers=headers(org))
        assert response.status_code == status


@pytest.mark.parametrize(
    ("org", "changes"),
    [
        (ORG_WASH, {}),  # proveedor sin indicar la orden
        (ORG_OTHER, {"order_id": ORDER_ID}),  # no participa en la orden
        (ORG_WASH, {"order_id": ORDER_ID, "vehicle_id": OTHER_VEHICLE_ID}),  # otro vehículo
        (ORG_RENT, {"order_id": ORDER_ID[:-1] + "0"}),  # orden inexistente
    ],
)
async def test_cannot_report_foreign_vehicle(client, session_factory, org, changes):
    response = await client.post("/v1/incidentes", json=report(**changes), headers=headers(org))
    assert response.status_code == 404
    assert await outbox(session_factory) == []


async def test_upstream_down_returns_503_and_leaves_nothing(client, deps, session_factory):
    deps.vehicles.down = True
    response = await client.post("/v1/incidentes", json=report(), headers=headers())
    assert response.status_code == 503 and await outbox(session_factory) == []


async def test_idempotency_key_creates_a_single_incident(client, deps, session_factory):
    auth = headers(**{"Idempotency-Key": "reporte-0001"})
    first = await client.post("/v1/incidentes", json=report(), headers=auth)
    deps.vehicles.down = True  # el reintento ni siquiera necesita a Vehículos
    again = await client.post("/v1/incidentes", json=report(), headers=auth)
    changed = await client.post("/v1/incidentes", json=report(title="Otra cosa"), headers=auth)

    assert first.json()["id"] == again.json()["id"] and changed.status_code == 422
    async with session_factory() as s:
        assert await s.scalar(select(func.count()).select_from(Incident)) == 1
    assert len(await outbox(session_factory)) == 1


async def test_full_flow_with_history_and_growing_version(client, session_factory):
    incident = await create(client, org=ORG_WASH, order_id=ORDER_ID)
    path = incident["id"]

    assert (await move(client, path, "IN_REVIEW", org=ORG_WASH, role="TECHNICIAN")).status_code == 200
    assert (await move(client, path, "RESOLVED", org=ORG_WASH, role="TECHNICIAN")).status_code == 200
    assert (await move(client, path, "CLOSED", org=ORG_WASH)).status_code == 403  # solo la dueña
    assert (await move(client, path, "CLOSED")).json()["version"] == 4
    assert (await move(client, path, "CLOSED")).json()["version"] == 4  # reintento sin efecto
    assert (await move(client, path, "IN_REVIEW")).status_code == 409  # ya es definitivo

    history = (await client.get(f"/v1/incidentes/{path}/historial", headers=headers())).json()
    assert [(h["from_status"], h["to_status"]) for h in history] == [
        ("REPORTED", "IN_REVIEW"),
        ("IN_REVIEW", "RESOLVED"),
        ("RESOLVED", "CLOSED"),
    ]
    events = await outbox(session_factory)
    assert [e["entityversion"] for e in events] == [1, 2, 3, 4]
    assert events[-1]["data"]["from_status"] == "RESOLVED"
    assert events[-1]["data"]["status"] == "CLOSED"


async def test_role_limits(client):
    incident = await create(client)
    assert (await move(client, incident["id"], "IN_REVIEW", role="OPERATOR")).status_code == 403
    assert (await move(client, incident["id"], "DISMISSED", role="TECHNICIAN")).status_code == 403
    assert (await move(client, incident["id"], "DISMISSED", role="SUPERVISOR")).status_code == 200


async def test_list_is_scoped_filtered_and_paginated(client):
    first = await create(client, severity="LOW")
    second = await create(client, org=ORG_WASH, order_id=ORDER_ID)
    third = await create(client)

    async def listing(query="", org=ORG_RENT):
        body = (await client.get(f"/v1/incidentes{query}", headers=headers(org))).json()
        return [i["id"] for i in body["incidents"]], body["next_before"]

    page, cursor = await listing("?limit=2")
    assert page == [third["id"], second["id"]]
    assert await listing(f"?limit=2&before={cursor}") == ([first["id"]], None)
    assert (await listing("?severity=LOW"))[0] == [first["id"]]
    assert (await listing(org=ORG_WASH))[0] == [second["id"]]
    assert (await listing(org=ORG_OTHER))[0] == []
    assert (await client.get("/v1/incidentes")).status_code == 401
