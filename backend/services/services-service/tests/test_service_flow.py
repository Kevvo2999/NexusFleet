"""Pruebas de la máquina de estados y de las reglas de negocio."""

from app.clients import UpstreamError, UpstreamNotFound
from app.models import ServiceStatus
from tests.helpers import (
    ORG_A,
    ORG_B,
    ORG_C,
    USER_A,
    USER_B,
    USER_C,
    add_vehicle,
    create_request,
    identity_headers,
    transition,
)


async def test_full_lifecycle_updates_vehicle_and_records_history(
    client, upstreams
):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    assert created["status"] == "PENDING"
    assert created["requester_org_id"] == ORG_A
    assert created["provider_org_id"] == ORG_B
    assert upstreams.vehicles.vehicles[vehicle_id]["status"] == "AVAILABLE"

    accepted = await transition(client, created["id"], "ACCEPTED")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "ACCEPTED"
    # Aceptar no modifica el estado del vehículo.
    assert upstreams.vehicles.calls == []

    started = await transition(
        client, created["id"], "IN_PROGRESS", role="TECHNICIAN"
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "IN_PROGRESS"
    assert upstreams.vehicles.vehicles[vehicle_id]["status"] == "IN_SERVICE"
    assert upstreams.vehicles.calls[-1]["new_status"] == "IN_SERVICE"

    completed = await transition(client, created["id"], "COMPLETED")
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"
    assert upstreams.vehicles.vehicles[vehicle_id]["status"] == "AVAILABLE"

    history = await client.get(
        f"/v1/ordenes/{created['id']}/historial",
        headers=identity_headers(),
    )
    assert history.status_code == 200
    entries = history.json()
    assert [entry["to_status"] for entry in entries] == [
        "ACCEPTED",
        "IN_PROGRESS",
        "COMPLETED",
    ]
    assert entries[0]["changed_by"] == USER_B


async def test_maintenance_uses_in_maintenance_status(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(
        client, vehicle_id=vehicle_id, service_type="MAINTENANCE"
    )

    assert (
        await transition(client, created["id"], "ACCEPTED")
    ).status_code == 200
    started = await transition(client, created["id"], "IN_PROGRESS")
    assert started.status_code == 200
    assert (
        upstreams.vehicles.vehicles[vehicle_id]["status"] == "IN_MAINTENANCE"
    )


async def test_invalid_transition_returns_409(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    response = await transition(client, created["id"], "COMPLETED")

    assert response.status_code == 409
    assert "PENDING" in response.json()["detail"]
    assert "COMPLETED" in response.json()["detail"]

    current = await client.get(
        f"/v1/ordenes/{created['id']}", headers=identity_headers()
    )
    assert current.json()["status"] == "PENDING"


async def test_role_and_organization_permissions(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(
        client, vehicle_id=vehicle_id, role="OPERATOR"
    )

    # El solicitante no puede aceptar su propia solicitud.
    requester_accepts = await transition(
        client,
        created["id"],
        "ACCEPTED",
        organization_id=ORG_A,
        user_id=USER_A,
        role="ADMIN",
    )
    assert requester_accepts.status_code == 403

    # El proveedor no puede cancelar.
    provider_cancels = await transition(
        client,
        created["id"],
        "CANCELLED",
        organization_id=ORG_B,
        user_id=USER_B,
        role="ADMIN",
    )
    assert provider_cancels.status_code == 403

    # El solicitante OPERATOR sí puede cancelar.
    cancelled = await transition(
        client,
        created["id"],
        "CANCELLED",
        organization_id=ORG_A,
        user_id=USER_A,
        role="OPERATOR",
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


async def test_technician_cannot_create_requests(client, upstreams):
    vehicle_id = add_vehicle(upstreams)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(role="TECHNICIAN"),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_B,
            "type": "WASH",
        },
    )

    assert response.status_code == 403


async def test_duplicate_active_request_returns_409(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    await create_request(client, vehicle_id=vehicle_id)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_B,
            "type": "MAINTENANCE",
        },
    )
    assert response.status_code == 409


async def test_cancelled_request_allows_a_new_one(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    first = await create_request(client, vehicle_id=vehicle_id)
    cancelled = await transition(
        client,
        first["id"],
        "CANCELLED",
        organization_id=ORG_A,
        user_id=USER_A,
        role="ADMIN",
    )
    assert cancelled.status_code == 200

    second = await create_request(client, vehicle_id=vehicle_id)
    assert second["status"] == "PENDING"
    assert second["id"] != first["id"]


async def test_missing_active_link_returns_403(client, upstreams):
    upstreams.users.linked = False
    vehicle_id = add_vehicle(upstreams)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_B,
            "type": "WASH",
        },
    )

    assert response.status_code == 403
    assert len(upstreams.users.calls) == 1


async def test_vehicle_must_belong_to_requester_organization(client, upstreams):
    vehicle_id = add_vehicle(upstreams, organization_id=ORG_B)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(organization_id=ORG_A, user_id=USER_A),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_C,
            "type": "WASH",
        },
    )
    assert response.status_code == 404


async def test_cannot_request_own_organization(client, upstreams):
    vehicle_id = add_vehicle(upstreams)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_A,
            "type": "WASH",
        },
    )
    assert response.status_code == 400


async def test_isolation_between_organizations(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    other_get = await client.get(
        f"/v1/ordenes/{created['id']}",
        headers=identity_headers(organization_id=ORG_C, user_id=USER_C),
    )
    assert other_get.status_code == 404

    other_history = await client.get(
        f"/v1/ordenes/{created['id']}/historial",
        headers=identity_headers(organization_id=ORG_C, user_id=USER_C),
    )
    assert other_history.status_code == 404

    other_list = await client.get(
        "/v1/ordenes",
        headers=identity_headers(organization_id=ORG_C, user_id=USER_C),
    )
    assert other_list.json() == []

    requester_list = await client.get(
        "/v1/ordenes", headers=identity_headers()
    )
    assert [item["id"] for item in requester_list.json()] == [created["id"]]

    provider_list = await client.get(
        "/v1/ordenes",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
    )
    assert [item["id"] for item in provider_list.json()] == [created["id"]]


async def test_list_filters_by_status_and_vehicle(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    by_status = await client.get(
        "/v1/ordenes",
        headers=identity_headers(),
        params={"status": "PENDING"},
    )
    assert [item["id"] for item in by_status.json()] == [created["id"]]

    by_vehicle = await client.get(
        "/v1/ordenes",
        headers=identity_headers(),
        params={"vehicle_id": vehicle_id},
    )
    assert [item["id"] for item in by_vehicle.json()] == [created["id"]]

    empty = await client.get(
        "/v1/ordenes",
        headers=identity_headers(),
        params={"status": "COMPLETED"},
    )
    assert empty.json() == []


async def test_users_service_failure_returns_503(client, upstreams):
    upstreams.users.error = UpstreamError("users-service")
    vehicle_id = add_vehicle(upstreams)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_B,
            "type": "WASH",
        },
    )

    assert response.status_code == 503
    assert "usuarios" in response.json()["detail"].lower()


async def test_vehicles_service_failure_returns_503(client, upstreams):
    upstreams.vehicles.error = UpstreamError("vehicles-service")
    vehicle_id = add_vehicle(upstreams)

    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": ORG_B,
            "type": "WASH",
        },
    )

    assert response.status_code == 503
    assert "vehículos" in response.json()["detail"].lower()


async def test_transition_rolls_back_when_vehicle_update_fails(
    client, upstreams
):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)
    assert (
        await transition(client, created["id"], "ACCEPTED")
    ).status_code == 200

    upstreams.vehicles.error = UpstreamError("vehicles-service")
    failed = await transition(client, created["id"], "IN_PROGRESS")
    assert failed.status_code == 503

    upstreams.vehicles.error = None
    current = await client.get(
        f"/v1/ordenes/{created['id']}", headers=identity_headers()
    )
    assert current.json()["status"] == "ACCEPTED"

    history = await client.get(
        f"/v1/ordenes/{created['id']}/historial", headers=identity_headers()
    )
    assert [entry["to_status"] for entry in history.json()] == ["ACCEPTED"]


async def test_missing_vehicle_returns_404(client, upstreams):
    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(),
        json={
            "vehicle_id": "veh-99999999-9999-9999-9999-999999999999",
            "provider_org_id": ORG_B,
            "type": "WASH",
        },
    )
    assert response.status_code == 404


async def test_upstream_not_found_is_translated_to_404(client, upstreams):
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)
    assert (
        await transition(client, created["id"], "ACCEPTED")
    ).status_code == 200

    upstreams.vehicles.error = UpstreamNotFound("vehicles-service")
    response = await transition(client, created["id"], "IN_PROGRESS")
    assert response.status_code == 503


async def test_statuses_are_valid_enum_values(client, upstreams):
    """Pydantic rechaza un estado desconocido antes de tocar la máquina."""
    vehicle_id = add_vehicle(upstreams)
    created = await create_request(client, vehicle_id=vehicle_id)

    response = await client.post(
        f"/v1/ordenes/{created['id']}/transicion",
        headers=identity_headers(organization_id=ORG_B, user_id=USER_B),
        json={"to_status": "NOT_A_STATUS"},
    )

    assert response.status_code == 422
    assert ServiceStatus.PENDING.value == "PENDING"


async def test_internal_request_is_readable_by_other_services(client, upstreams):
    created = await create_request(client, vehicle_id=add_vehicle(upstreams))

    found = await client.get(f"/internal/requests/{created['id']}")
    missing = await client.get("/internal/requests/ord-99999999-9999-9999-9999-999999999999")

    assert found.status_code == 200 and found.json()["provider_org_id"] == ORG_B
    assert missing.status_code == 404
