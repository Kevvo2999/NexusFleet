"""Pruebas de los proxies de vehículos y solicitudes, y del bloqueo interno."""

import pytest

from tests.conftest import make_token


async def test_vehicles_route_requires_token(client, vehicles_upstream):
    response = await client.get("/v1/vehiculos")

    assert response.status_code == 401
    assert vehicles_upstream.calls == []
    assert response.headers["X-Request-ID"]


async def test_vehicles_route_forwards_identity_from_jwt(
    client, vehicles_upstream
):
    token = make_token(
        user_id="33333333-3333-3333-3333-333333333333",
        organization_id="44444444-4444-4444-4444-444444444444",
        role="SUPERVISOR",
    )

    response = await client.get(
        "/v1/vehiculos",
        headers={
            "Authorization": f"Bearer {token}",
            "X-User-Id": "99999999-9999-9999-9999-999999999999",
            "X-Org-Id": "88888888-8888-8888-8888-888888888888",
            "X-User-Role": "ADMIN",
        },
    )

    assert response.status_code == 200
    assert vehicles_upstream.calls[0]["path"] == "/v1/vehiculos"
    assert (
        vehicles_upstream.headers["x-user-id"]
        == "33333333-3333-3333-3333-333333333333"
    )
    assert (
        vehicles_upstream.headers["x-org-id"]
        == "44444444-4444-4444-4444-444444444444"
    )
    assert vehicles_upstream.headers["x-user-role"] == "SUPERVISOR"


async def test_services_route_requires_token(client, services_upstream):
    response = await client.post("/v1/ordenes", json={})

    assert response.status_code == 401
    assert services_upstream.calls == []


async def test_services_route_forwards_to_requests_path(
    client, services_upstream
):
    token = make_token(role="OPERATOR")

    response = await client.get(
        "/v1/ordenes",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert services_upstream.calls[0]["path"] == "/v1/ordenes"
    assert services_upstream.headers["x-user-role"] == "OPERATOR"


async def test_notifications_route_requires_token_and_forwards_identity(
    client, notifications_upstream
):
    denied = await client.get("/v1/notificaciones")
    assert denied.status_code == 401
    assert notifications_upstream.calls == []

    token = make_token(
        organization_id="44444444-4444-4444-4444-444444444444", role="TECHNICIAN"
    )
    response = await client.get(
        "/v1/notificaciones?unread=true",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Org-Id": "88888888-8888-8888-8888-888888888888",
        },
    )

    assert response.status_code == 200
    call = notifications_upstream.calls[0]
    assert call["path"] == "/v1/notificaciones" and call["query"] == [("unread", "true")]
    assert (
        notifications_upstream.headers["x-org-id"]
        == "44444444-4444-4444-4444-444444444444"
    )


async def test_incidents_route_requires_token_and_keeps_idempotency_key(
    client, incidents_upstream
):
    denied = await client.post("/v1/incidentes", json={})
    assert denied.status_code == 401
    assert incidents_upstream.calls == []

    response = await client.post(
        "/v1/incidentes",
        json={},
        headers={
            "Authorization": f"Bearer {make_token(role='TECHNICIAN')}",
            "Idempotency-Key": "reporte-0001",
        },
    )

    assert response.status_code == 200
    assert incidents_upstream.calls[0]["path"] == "/v1/incidentes"
    assert incidents_upstream.headers["idempotency-key"] == "reporte-0001"
    assert incidents_upstream.headers["x-user-role"] == "TECHNICIAN"


@pytest.mark.parametrize(
    "path",
    [
        "/v1/internal/names",
        "/v1/desconocido",
        "/v1/",
        "/internal/names",
        "/api/vehicles/vehicles",
        # httpx resuelve los "..": sin bloquearlos se llegaría a /internal/*.
        "/v1/vehiculos/%2e%2e/%2e%2e/internal/vehicles/veh-1",
        "/v1/vehiculos/%2E%2E%2F%2E%2E%2Finternal/vehicles/veh-1",
        "/v1/vehiculos/%2e/x",
    ],
)
async def test_internal_and_unknown_paths_are_not_forwarded(
    client, upstream, vehicles_upstream, path
):
    response = await client.get(path, headers={"Authorization": f"Bearer {make_token()}"})

    assert response.status_code == 404
    assert upstream.calls == [] and vehicles_upstream.calls == []


async def test_encoded_question_mark_stays_in_the_path(client, vehicles_upstream):
    response = await client.get(
        "/v1/vehiculos/a%3Fstatus=X?status=AVAILABLE",
        headers={"Authorization": f"Bearer {make_token()}"},
    )

    assert response.status_code == 200
    call = vehicles_upstream.calls[0]
    assert call["path"] == "/v1/vehiculos/a%3Fstatus%3DX"
    assert call["query"] == [("status", "AVAILABLE")]


async def test_generated_request_id_is_a_correlation_id(client):
    response = await client.get("/health")

    assert response.headers["X-Request-ID"].startswith("cor-")


async def test_health_includes_all_services(client):
    response = await client.get("/v1/salud")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["services"]["gateway"]["status"] == "up"
    for name in (
        "users-service",
        "vehicles-service",
        "services-service",
        "monitoring-service",
        "notifications-service",
        "incidents-service",
    ):
        assert body["services"][name]["status"] == "up"
