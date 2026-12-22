"""Utilidades compartidas por las pruebas."""

from httpx import AsyncClient

DEFAULT_PASSWORD = "ClaveSegura123"


async def register_organization(
    client: AsyncClient,
    *,
    organization_name: str = "Renta Norte",
    organization_type: str = "RENTAL",
    full_name: str = "Admin Norte",
    email: str = "admin@renta-norte.example.com",
    password: str = DEFAULT_PASSWORD,
) -> dict:
    response = await client.post(
        "/auth/register-organization",
        json={
            "organization_name": organization_name,
            "organization_type": organization_type,
            "full_name": full_name,
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def user_headers(user: dict, role: str | None = None) -> dict[str, str]:
    return {
        "X-User-Id": user["id"],
        "X-Org-Id": user["organization_id"],
        "X-User-Role": role or user["role"],
    }


def identity_headers(body: dict, role: str | None = None) -> dict[str, str]:
    return user_headers(body["user"], role)


async def login(
    client: AsyncClient,
    email: str,
    password: str = DEFAULT_PASSWORD,
) -> dict:
    response = await client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()
