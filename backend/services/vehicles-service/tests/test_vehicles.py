"""Pruebas de endpoints de vehículos."""

from tests.helpers import (
    BRANCH_B,
    BRANCH_CENTRO,
    BRANCH_NORTE,
    ORG_A,
    ORG_B,
    USER_A,
    USER_B,
    identity_headers,
    vehicle_payload,
)


async def create_vehicle(
    client,
    *,
    headers: dict[str, str] | None = None,
    **overrides,
) -> dict:
    response = await client.post(
        "/v1/vehiculos",
        headers=headers or identity_headers(),
        json=vehicle_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_admin_can_create_vehicle_in_own_organization(client):
    vehicle = await create_vehicle(client)

    assert vehicle["organization_id"] == ORG_A
    assert vehicle["plate"] == "ABC-123"
    assert vehicle["status"] == "AVAILABLE"


async def test_plate_is_normalized_and_unique_per_organization(client):
    await create_vehicle(client, plate="abc-123")

    duplicate = await client.post(
        "/v1/vehiculos",
        headers=identity_headers(),
        json=vehicle_payload(plate="ABC-123"),
    )
    assert duplicate.status_code == 409

    other_org = await client.post(
        "/v1/vehiculos",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
        json=vehicle_payload(plate="ABC-123", branch_id=BRANCH_B),
    )
    assert other_org.status_code == 201


async def test_operator_cannot_create_or_update_vehicles(client):
    creation = await client.post(
        "/v1/vehiculos",
        headers=identity_headers(role="OPERATOR"),
        json=vehicle_payload(),
    )
    assert creation.status_code == 403

    vehicle = await create_vehicle(client)
    update = await client.patch(
        f"/v1/vehiculos/{vehicle['id']}",
        headers=identity_headers(role="OPERATOR"),
        json={"brand": "Honda"},
    )
    assert update.status_code == 403


async def test_supervisor_can_create_and_update_vehicle(client):
    vehicle = await create_vehicle(
        client,
        headers=identity_headers(role="SUPERVISOR"),
    )

    response = await client.patch(
        f"/v1/vehiculos/{vehicle['id']}",
        headers=identity_headers(role="SUPERVISOR"),
        json={"brand": "Honda", "branch_id": BRANCH_NORTE},
    )
    assert response.status_code == 200
    assert response.json()["brand"] == "Honda"
    assert response.json()["branch_id"] == BRANCH_NORTE


async def test_list_filters_and_organization_isolation(client):
    await create_vehicle(client, plate="AAA-111", branch_id=BRANCH_CENTRO)
    await create_vehicle(client, plate="BBB-222", branch_id=BRANCH_NORTE)
    other = await client.post(
        "/v1/vehiculos",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
        json=vehicle_payload(plate="CCC-333", branch_id=BRANCH_B),
    )
    assert other.status_code == 201

    filtered = await client.get(
        "/v1/vehiculos",
        headers=identity_headers(),
        params={"branch_id": BRANCH_NORTE},
    )
    assert filtered.status_code == 200
    assert [item["plate"] for item in filtered.json()] == ["BBB-222"]

    by_status = await client.get(
        "/v1/vehiculos",
        headers=identity_headers(),
        params={"status": "AVAILABLE"},
    )
    assert {item["plate"] for item in by_status.json()} == {"AAA-111", "BBB-222"}


async def test_get_vehicle_from_other_organization_returns_404(client):
    vehicle = await create_vehicle(client)

    response = await client.get(
        f"/v1/vehiculos/{vehicle['id']}",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
    )
    assert response.status_code == 404

    update = await client.patch(
        f"/v1/vehiculos/{vehicle['id']}",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
        json={"brand": "Honda"},
    )
    assert update.status_code == 404


async def test_requires_identity_headers(client):
    response = await client.get("/v1/vehiculos")
    assert response.status_code == 401


async def test_ids_have_prefix_and_version_7(client):
    vehicle = (
        await client.post("/v1/vehiculos", json=vehicle_payload(), headers=identity_headers())
    ).json()

    assert vehicle["id"].startswith("veh-") and vehicle["id"][18] == "7"
    assert vehicle["organization_id"] == ORG_A


async def test_only_ids_with_the_right_prefix_are_accepted(client):
    vehicle = (
        await client.post("/v1/vehiculos", json=vehicle_payload(), headers=identity_headers())
    ).json()
    bare = vehicle["id"].removeprefix("veh-")

    for wrong in (bare, f"ord-{bare}", "veh-1"):
        response = await client.get(f"/v1/vehiculos/{wrong}", headers=identity_headers())
        assert response.status_code == 422


async def test_identity_from_a_session_older_than_the_prefixes(client):
    await client.post("/v1/vehiculos", json=vehicle_payload(), headers=identity_headers())

    old_session = identity_headers(
        organization_id=ORG_A.removeprefix("org-"), user_id=USER_A.removeprefix("usr-")
    )
    response = await client.get("/v1/vehiculos", headers=old_session)

    assert len(response.json()) == 1
