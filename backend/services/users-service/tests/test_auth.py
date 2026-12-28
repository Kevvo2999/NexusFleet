"""Pruebas de registro, login, refresh y acceso sin identidad."""

from app.core.security import decode_token
from tests.helpers import DEFAULT_PASSWORD, identity_headers, login, register_organization


async def test_register_organization_creates_admin(client):
    body = await register_organization(client)

    assert body["organization"]["name"] == "Renta Norte"
    assert body["organization"]["type"] == "RENTAL"
    assert body["user"]["role"] == "ADMIN"
    assert body["user"]["organization_id"] == body["organization"]["id"]
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


async def test_register_duplicate_email_returns_409(client):
    await register_organization(client)

    response = await client.post(
        "/v1/auth/registro",
        json={
            "organization_name": "Otra Renta",
            "organization_type": "RENTAL",
            "full_name": "Otra Persona",
            "email": "admin@renta-norte.example.com",
            "password": DEFAULT_PASSWORD,
        },
    )

    assert response.status_code == 409


async def test_login_and_me_with_token_claims(client):
    body = await register_organization(client)
    tokens = await login(client, "admin@renta-norte.example.com")

    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 15 * 60
    assert tokens["access_token"] != tokens["refresh_token"]

    claims = decode_token(tokens["access_token"], expected_type="access")
    assert claims["user_id"] == body["user"]["id"]
    assert claims["organization_id"] == body["organization"]["id"]
    assert claims["role"] == "ADMIN"

    response = await client.get("/v1/usuarios/yo", headers=identity_headers(body))
    assert response.status_code == 200
    assert response.json()["email"] == "admin@renta-norte.example.com"


async def test_me_without_identity_headers_returns_401(client):
    response = await client.get("/v1/usuarios/yo")
    assert response.status_code == 401


async def test_login_with_wrong_password_returns_generic_error(client):
    await register_organization(client)

    wrong = await client.post(
        "/v1/auth/login",
        json={
            "email": "admin@renta-norte.example.com",
            "password": "ClaveIncorrecta123",
        },
    )
    unknown = await client.post(
        "/v1/auth/login",
        json={
            "email": "nadie@renta-norte.example.com",
            "password": "ClaveIncorrecta123",
        },
    )

    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]


async def test_refresh_token_flow(client):
    await register_organization(client)
    tokens = await login(client, "admin@renta-norte.example.com")

    response = await client.post(
        "/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    refreshed = response.json()
    assert refreshed["access_token"]
    assert refreshed["expires_in"] == 15 * 60
    decode_token(refreshed["access_token"], expected_type="access")


async def test_access_token_cannot_be_used_as_refresh(client):
    await register_organization(client)
    tokens = await login(client, "admin@renta-norte.example.com")

    response = await client.post(
        "/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    )
    assert response.status_code == 401
