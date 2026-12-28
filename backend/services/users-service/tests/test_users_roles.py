"""Pruebas de roles y permisos dentro de una organización."""

from tests.helpers import (
    DEFAULT_PASSWORD,
    identity_headers,
    register_organization,
    user_headers,
)


async def create_user(client, admin: dict, email: str, role: str = "OPERATOR") -> dict:
    response = await client.post(
        "/v1/usuarios",
        headers=identity_headers(admin),
        json={
            "full_name": f"Usuario {role}",
            "email": email,
            "password": DEFAULT_PASSWORD,
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_admin_can_create_and_list_users(client):
    admin = await register_organization(client)
    created = await create_user(client, admin, "operador@renta-norte.example.com")

    assert created["role"] == "OPERATOR"
    assert created["organization_id"] == admin["organization"]["id"]

    response = await client.get("/v1/usuarios", headers=identity_headers(admin))
    assert response.status_code == 200
    emails = {user["email"] for user in response.json()}
    assert emails == {
        "admin@renta-norte.example.com",
        "operador@renta-norte.example.com",
    }


async def test_operator_cannot_create_users(client):
    admin = await register_organization(client)
    operator = await create_user(
        client, admin, "operador@renta-norte.example.com", role="OPERATOR"
    )

    response = await client.post(
        "/v1/usuarios",
        headers=user_headers(operator),
        json={
            "full_name": "Otro Operador",
            "email": "otro@renta-norte.example.com",
            "password": DEFAULT_PASSWORD,
            "role": "OPERATOR",
        },
    )
    assert response.status_code == 403

    listing = await client.get("/v1/usuarios", headers=user_headers(operator))
    assert listing.status_code == 403


async def test_supervisor_can_list_but_not_create(client):
    admin = await register_organization(client)
    supervisor = await create_user(
        client, admin, "supervisor@renta-norte.example.com", role="SUPERVISOR"
    )

    listing = await client.get("/v1/usuarios", headers=user_headers(supervisor))
    assert listing.status_code == 200

    creation = await client.post(
        "/v1/usuarios",
        headers=user_headers(supervisor),
        json={
            "full_name": "Nuevo",
            "email": "nuevo@renta-norte.example.com",
            "password": DEFAULT_PASSWORD,
            "role": "OPERATOR",
        },
    )
    assert creation.status_code == 403


async def test_admin_updates_role_and_active_flag(client):
    admin = await register_organization(client)
    operator = await create_user(client, admin, "operador@renta-norte.example.com")

    response = await client.patch(
        f"/v1/usuarios/{operator['id']}",
        headers=identity_headers(admin),
        json={"role": "TECHNICIAN", "is_active": False},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["role"] == "TECHNICIAN"
    assert updated["is_active"] is False

    # Un usuario desactivado ya no puede operar aunque tenga cabeceras válidas.
    blocked = await client.get(
        "/v1/usuarios/yo", headers=user_headers(operator, role="TECHNICIAN")
    )
    assert blocked.status_code == 401
