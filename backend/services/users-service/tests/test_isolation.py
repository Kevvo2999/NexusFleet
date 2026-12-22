"""Pruebas de aislamiento entre organizaciones y vínculos."""

from tests.helpers import (
    DEFAULT_PASSWORD,
    identity_headers,
    register_organization,
    user_headers,
)


async def test_admin_cannot_see_other_organization_users(client):
    org_a = await register_organization(
        client,
        organization_name="Renta A",
        email="admin@renta-a.example.com",
        full_name="Admin A",
    )
    org_b = await register_organization(
        client,
        organization_name="Taller B",
        organization_type="WORKSHOP",
        email="admin@taller-b.example.com",
        full_name="Admin B",
    )

    created = await client.post(
        "/users",
        headers=identity_headers(org_a),
        json={
            "full_name": "Operador A",
            "email": "operador@renta-a.example.com",
            "password": DEFAULT_PASSWORD,
            "role": "OPERATOR",
        },
    )
    assert created.status_code == 201

    listing = await client.get("/users", headers=identity_headers(org_b))
    assert listing.status_code == 200
    emails = {user["email"] for user in listing.json()}
    assert emails == {"admin@taller-b.example.com"}

    update = await client.patch(
        f"/users/{created.json()['id']}",
        headers=identity_headers(org_b),
        json={"role": "ADMIN"},
    )
    assert update.status_code == 404


async def test_cannot_mix_user_and_organization_headers(client):
    org_a = await register_organization(
        client,
        organization_name="Renta A",
        email="admin@renta-a.example.com",
    )
    org_b = await register_organization(
        client,
        organization_name="Taller B",
        organization_type="WORKSHOP",
        email="admin@taller-b.example.com",
    )

    forged = {
        "X-User-Id": org_a["user"]["id"],
        "X-Org-Id": org_b["organization"]["id"],
        "X-User-Role": "ADMIN",
    }
    response = await client.get("/me", headers=forged)
    assert response.status_code == 401


async def test_organization_me_returns_own_organization(client):
    org_a = await register_organization(
        client,
        organization_name="Renta A",
        email="admin@renta-a.example.com",
    )
    org_b = await register_organization(
        client,
        organization_name="Taller B",
        organization_type="WORKSHOP",
        email="admin@taller-b.example.com",
    )

    response = await client.get(
        "/organizations/me", headers=identity_headers(org_a)
    )
    assert response.status_code == 200
    assert response.json()["id"] == org_a["organization"]["id"]
    assert response.json()["id"] != org_b["organization"]["id"]


async def test_organization_link_lifecycle_and_permissions(client):
    org_a = await register_organization(
        client,
        organization_name="Renta A",
        email="admin@renta-a.example.com",
    )
    org_b = await register_organization(
        client,
        organization_name="Taller B",
        organization_type="WORKSHOP",
        email="admin@taller-b.example.com",
    )

    created = await client.post(
        "/organization-links",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert created.status_code == 201, created.text
    link = created.json()
    assert link["requester_org_id"] == org_a["organization"]["id"]
    assert link["provider_org_id"] == org_b["organization"]["id"]
    assert link["status"] == "ACTIVE"

    duplicate = await client.post(
        "/organization-links",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert duplicate.status_code == 409

    self_link = await client.post(
        "/organization-links",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_a["organization"]["id"]},
    )
    assert self_link.status_code == 400

    listing_b = await client.get(
        "/organization-links", headers=identity_headers(org_b)
    )
    assert listing_b.status_code == 200
    assert [item["id"] for item in listing_b.json()] == [link["id"]]

    operator = await client.post(
        "/users",
        headers=identity_headers(org_a),
        json={
            "full_name": "Operador A",
            "email": "operador@renta-a.example.com",
            "password": DEFAULT_PASSWORD,
            "role": "OPERATOR",
        },
    )
    assert operator.status_code == 201
    forbidden = await client.post(
        "/organization-links",
        headers=user_headers(operator.json()),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert forbidden.status_code == 403
