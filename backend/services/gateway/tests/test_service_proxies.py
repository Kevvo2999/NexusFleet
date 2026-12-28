"""Pruebas de los proxies de vehículos y solicitudes, y del bloqueo interno."""

from tests.conftest import make_token


async def test_vehicles_route_requires_token(client, vehicles_upstream):
    response = await client.get("/api/vehicles/vehicles")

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
        "/api/vehicles/vehicles",
        headers={
            "Authorization": f"Bearer {token}",
            "X-User-Id": "99999999-9999-9999-9999-999999999999",
            "X-Org-Id": "88888888-8888-8888-8888-888888888888",
            "X-User-Role": "ADMIN",
        },
    )

    assert response.status_code == 200
    assert vehicles_upstream.calls[0]["path"] == "/vehicles"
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
    response = await client.post("/api/services/requests", json={})

    assert response.status_code == 401
    assert services_upstream.calls == []


async def test_services_route_forwards_to_requests_path(
    client, services_upstream
):
    token = make_token(role="OPERATOR")

    response = await client.get(
        "/api/services/requests",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert services_upstream.calls[0]["path"] == "/requests"
    assert services_upstream.headers["x-user-role"] == "OPERATOR"


async def test_notifications_route_requires_token_and_forwards_identity(
    client, notifications_upstream
):
    denied = await client.get("/api/notifications/notifications")
    assert denied.status_code == 401
    assert notifications_upstream.calls == []

    token = make_token(
        organization_id="44444444-4444-4444-4444-444444444444", role="TECHNICIAN"
    )
    response = await client.get(
        "/api/notifications/notifications?unread=true",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Org-Id": "88888888-8888-8888-8888-888888888888",
        },
    )

    assert response.status_code == 200
    call = notifications_upstream.calls[0]
    assert call["path"] == "/notifications" and call["query"] == [("unread", "true")]
    assert (
        notifications_upstream.headers["x-org-id"]
        == "44444444-4444-4444-4444-444444444444"
    )


async def test_incidents_route_requires_token_and_keeps_idempotency_key(
    client, incidents_upstream
):
    denied = await client.post("/api/incidents/incidents", json={})
    assert denied.status_code == 401
    assert incidents_upstream.calls == []

    response = await client.post(
        "/api/incidents/incidents",
        json={},
        headers={
            "Authorization": f"Bearer {make_token(role='TECHNICIAN')}",
            "Idempotency-Key": "reporte-0001",
        },
    )

    assert response.status_code == 200
    assert incidents_upstream.calls[0]["path"] == "/incidents"
    assert incidents_upstream.headers["idempotency-key"] == "reporte-0001"
    assert incidents_upstream.headers["x-user-role"] == "TECHNICIAN"


async def test_internal_paths_are_blocked_on_all_prefixes(
    client, upstream, vehicles_upstream, services_upstream
):
    token = make_token()
    headers = {"Authorization": f"Bearer {token}"}

    users_internal = await client.get(
        "/api/users/internal/organization-links/check", headers=headers
    )
    vehicles_internal = await client.get(
        "/api/vehicles/internal/vehicles/99999999-9999-9999-9999-999999999999",
        headers=headers,
    )
    services_internal = await client.get(
        "/api/services/internal/anything", headers=headers
    )

    assert users_internal.status_code == 404
    assert vehicles_internal.status_code == 404
    assert services_internal.status_code == 404
    assert upstream.calls == []
    assert vehicles_upstream.calls == []
    assert services_upstream.calls == []


async def test_health_includes_all_services(client):
    response = await client.get("/api/health")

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
