"""Pruebas de los endpoints internos y del historial de estados."""

from tests.helpers import USER_B, identity_headers, vehicle_payload


async def create_vehicle(client) -> dict:
    response = await client.post(
        "/v1/vehiculos",
        headers=identity_headers(),
        json=vehicle_payload(),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_internal_get_and_status_update_record_history(client):
    vehicle = await create_vehicle(client)
    url = f"/internal/vehicles/{vehicle['id']}"

    fetched = await client.get(url)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == vehicle["id"]

    updated = await client.patch(
        f"{url}/status",
        json={"status": "IN_SERVICE", "changed_by": USER_B},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["previous_status"] == "AVAILABLE"
    assert body["vehicle"]["status"] == "IN_SERVICE"

    history = await client.get(
        f"/v1/vehiculos/{vehicle['id']}/historial",
        headers=identity_headers(),
    )
    assert history.status_code == 200
    entries = history.json()
    assert len(entries) == 1
    assert entries[0]["from_status"] == "AVAILABLE"
    assert entries[0]["to_status"] == "IN_SERVICE"
    assert entries[0]["changed_by"] == USER_B


async def test_same_status_is_idempotent_and_does_not_duplicate_history(client):
    vehicle = await create_vehicle(client)
    url = f"/internal/vehicles/{vehicle['id']}/status"

    first = await client.patch(
        url, json={"status": "IN_MAINTENANCE", "changed_by": USER_B}
    )
    assert first.status_code == 200

    second = await client.patch(
        url, json={"status": "IN_MAINTENANCE", "changed_by": USER_B}
    )
    assert second.status_code == 200
    assert second.json()["previous_status"] == "IN_MAINTENANCE"

    history = await client.get(
        f"/v1/vehiculos/{vehicle['id']}/historial",
        headers=identity_headers(),
    )
    assert len(history.json()) == 1


async def test_internal_vehicle_not_found_returns_404(client):
    missing = "veh-99999999-9999-9999-9999-999999999999"

    get_response = await client.get(f"/internal/vehicles/{missing}")
    assert get_response.status_code == 404

    patch_response = await client.patch(
        f"/internal/vehicles/{missing}/status",
        json={"status": "AVAILABLE", "changed_by": USER_B},
    )
    assert patch_response.status_code == 404
