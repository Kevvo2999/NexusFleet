"""Pruebas de la relación entre el vehículo y su sucursal."""

import pytest
from sqlalchemy import select

from app.clients import UpstreamError
from app.models import OutboxEvent, Vehicle
from app.services.branch_backfill import link_branches
from tests.helpers import (
    BRANCH_B,
    BRANCH_CENTRO,
    BRANCH_CLOSED,
    BRANCH_NORTE,
    ORG_A,
    identity_headers,
    vehicle_payload,
)

ORG_GONE = "org-eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"


async def create(client, **changes):
    return await client.post(
        "/v1/vehiculos", json=vehicle_payload(**changes), headers=identity_headers()
    )


@pytest.mark.parametrize(
    ("branch_id", "status"),
    [
        (BRANCH_B, 404),  # es de otra empresa
        (BRANCH_CLOSED, 409),
        ("Centro", 422),  # ya no se acepta el nombre
    ],
)
async def test_vehicle_needs_an_active_branch_of_its_organization(client, branch_id, status):
    assert (await create(client, branch_id=branch_id)).status_code == status

    vehicle = (await create(client)).json()
    response = await client.patch(
        f"/v1/vehiculos/{vehicle['id']}",
        json={"branch_id": branch_id},
        headers=identity_headers(),
    )
    assert response.status_code == status


async def test_without_users_service_only_branch_changes_fail(client, users):
    vehicle = (await create(client)).json()
    path = f"/v1/vehiculos/{vehicle['id']}"
    users.down = True

    assert (await create(client, plate="XYZ-1")).status_code == 503
    moved = await client.patch(path, json={"branch_id": BRANCH_NORTE}, headers=identity_headers())
    assert moved.status_code == 503
    # Un formulario puede reenviar la sucursal que ya tenía.
    same = {"brand": "Honda", "branch_id": BRANCH_CENTRO}
    assert (await client.patch(path, json=same, headers=identity_headers())).status_code == 200


async def test_vehicles_with_text_are_linked_once(client, session_factory, users):
    def old(plate, organization_id, branch):
        return Vehicle(
            organization_id=organization_id, plate=plate, brand="Kia", model="Rio",
            year=2020, legacy_branch=branch,
        )

    async with session_factory() as db:
        db.add_all([
            old("A1", ORG_A, "Norte"), old("A2", ORG_A, "norte"), old("G1", ORG_GONE, "Norte"),
        ])
        await db.commit()

    users.down = True
    with pytest.raises(UpstreamError):
        await link_branches(session_factory, users)
    users.down = False
    assert await link_branches(session_factory, users) == 2
    assert await link_branches(session_factory, users) == 0

    listed = (
        await client.get(
            "/v1/vehiculos", params={"branch_id": BRANCH_NORTE}, headers=identity_headers()
        )
    ).json()
    assert [(v["plate"], v["version"]) for v in listed] == [("A1", 2), ("A2", 2)]
    async with session_factory() as db:
        events = list(await db.scalars(select(OutboxEvent)))
        texts = set(await db.scalars(select(Vehicle.legacy_branch)))
    assert [e.payload["data"]["branch_id"] for e in events] == [BRANCH_NORTE] * 2
    assert texts == {"Norte", "norte"}  # el texto original se conserva
