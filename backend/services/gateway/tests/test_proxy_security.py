"""Pruebas de protección de rutas y limpieza de cabeceras en el gateway."""

from tests.conftest import make_token


async def test_protected_route_without_token_returns_401(client, upstream):
    response = await client.get("/api/users/users")

    assert response.status_code == 401
    assert upstream.calls == []
    assert response.headers["X-Request-ID"]


async def test_refresh_token_is_rejected_on_protected_route(client, upstream):
    token = make_token(token_type="refresh")

    response = await client.get(
        "/api/users/users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401
    assert upstream.calls == []


async def test_expired_token_is_rejected(client, upstream):
    token = make_token(expires_in=-60)

    response = await client.get(
        "/api/users/users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401
    assert upstream.calls == []


async def test_valid_token_injects_claims_and_ignores_spoofed_headers(
    client, upstream
):
    token = make_token(
        user_id="33333333-3333-3333-3333-333333333333",
        organization_id="44444444-4444-4444-4444-444444444444",
        role="OPERATOR",
    )

    response = await client.get(
        "/api/users/users",
        headers={
            "Authorization": f"Bearer {token}",
            "X-User-Id": "99999999-9999-9999-9999-999999999999",
            "X-Org-Id": "88888888-8888-8888-8888-888888888888",
            "X-User-Role": "ADMIN",
        },
    )

    assert response.status_code == 200
    assert len(upstream.calls) == 1
    assert upstream.headers["x-user-id"] == "33333333-3333-3333-3333-333333333333"
    assert (
        upstream.headers["x-org-id"] == "44444444-4444-4444-4444-444444444444"
    )
    assert upstream.headers["x-user-role"] == "OPERATOR"


async def test_public_routes_are_forwarded_without_token(client, upstream):
    response = await client.post(
        "/api/users/auth/login",
        json={"email": "persona@example.com", "password": "ClaveSegura123"},
        headers={
            "X-User-Id": "99999999-9999-9999-9999-999999999999",
            "X-User-Role": "ADMIN",
        },
    )

    assert response.status_code == 200
    assert upstream.calls[0]["path"] == "/auth/login"
    assert "x-user-id" not in upstream.headers
    assert "x-user-role" not in upstream.headers


async def test_firebase_exchange_is_public_and_strips_identity(client, upstream):
    response = await client.post(
        "/api/users/auth/firebase",
        json={"id_token": "x" * 40},
        headers={"X-Org-Id": "99999999-9999-9999-9999-999999999999"},
    )

    assert response.status_code == 200
    assert upstream.calls[0]["path"] == "/auth/firebase"
    assert "x-org-id" not in upstream.headers


async def test_proxy_health_is_public(client, upstream):
    response = await client.get("/api/users/health")

    assert response.status_code == 200
    assert upstream.calls[0]["path"] == "/health"


async def test_malformed_authorization_returns_401(client, upstream):
    response = await client.get(
        "/api/users/me", headers={"Authorization": "Token abc"}
    )

    assert response.status_code == 401
    assert upstream.calls == []
