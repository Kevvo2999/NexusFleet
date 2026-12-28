"""Derivación a un taller y diagnósticos de solo agregado."""

from sqlalchemy import select

from app.models import OutboxEvent
from tests.helpers import ORDER_ID, ORG_OTHER, ORG_RENT, ORG_SHOP, ORG_WASH, create, headers, move


async def assign(client, incident_id, workshop=ORG_SHOP, **auth):
    return await client.post(
        f"/v1/incidentes/{incident_id}/derivacion",
        json={"workshop_org_id": workshop},
        headers=headers(**auth),
    )


async def diagnose(client, incident_id, text="Pastillas gastadas", org=ORG_SHOP, **auth):
    return await client.post(
        f"/v1/incidentes/{incident_id}/diagnosticos", json={"text": text}, headers=headers(org, **auth)
    )


async def test_workshop_participates_only_after_being_assigned(client, session_factory):
    incident = await create(client)
    path = f"/v1/incidentes/{incident['id']}"
    assert (await client.get(path, headers=headers(ORG_SHOP))).status_code == 404

    for _ in range(2):  # derivar dos veces al mismo taller no repite el evento
        assert (await assign(client, incident["id"])).json()["workshop_org_id"] == ORG_SHOP
    assert (await client.get(path, headers=headers(ORG_SHOP))).status_code == 200
    moved = await move(client, incident["id"], "IN_REVIEW", org=ORG_SHOP, role="TECHNICIAN")
    assert moved.status_code == 200

    async with session_factory() as s:
        events = [e.payload for e in await s.scalars(select(OutboxEvent).order_by(OutboxEvent.lamport))]
    assert [e["type"] for e in events] == [
        "incidente.reportado", "incidente.derivado", "incidente.estado-cambiado",
    ]
    assert events[1]["data"]["workshop_org_id"] == ORG_SHOP


async def test_only_the_owner_assigns_and_only_to_linked_workshops(client):
    incident = await create(client, org=ORG_WASH, order_id=ORDER_ID)
    assert (await assign(client, incident["id"], org=ORG_WASH)).status_code == 403
    assert (await assign(client, incident["id"], role="OPERATOR")).status_code == 403
    assert (await assign(client, incident["id"], workshop=ORG_OTHER)).status_code == 403
    await move(client, incident["id"], "DISMISSED")
    assert (await assign(client, incident["id"])).status_code == 409


async def test_diagnoses_are_appended_once_per_key(client):
    incident = await create(client)
    await assign(client, incident["id"])
    key = {"Idempotency-Key": "diagnostico-1"}

    first = await diagnose(client, incident["id"], role="TECHNICIAN", **key)
    again = await diagnose(client, incident["id"], role="TECHNICIAN", **key)
    other = await diagnose(client, incident["id"], text="Otro", role="TECHNICIAN", **key)
    await diagnose(client, incident["id"], text="Cambiar también los discos")

    assert first.status_code == 201 and first.json()["version"] == again.json()["version"] and other.status_code == 422
    listed = await client.get(f"/v1/incidentes/{incident['id']}/diagnosticos", headers=headers(ORG_RENT))
    assert [d["text"] for d in listed.json()] == ["Pastillas gastadas", "Cambiar también los discos"]
    assert (await diagnose(client, incident["id"], role="OPERATOR")).status_code == 403
    assert (await diagnose(client, incident["id"], org=ORG_OTHER)).status_code == 404
