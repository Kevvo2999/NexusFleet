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
        "/v1/usuarios",
        headers=identity_headers(org_a),
        json={
            "full_name": "Operador A",
            "email": "operador@renta-a.example.com",
            "password": DEFAULT_PASSWORD,
            "role": "OPERATOR",
        },
    )
    assert created.status_code == 201

    listing = await client.get("/v1/usuarios", headers=identity_headers(org_b))
    assert listing.status_code == 200
    emails = {user["email"] for user in listing.json()}
    assert emails == {"admin@taller-b.example.com"}

    update = await client.patch(
        f"/v1/usuarios/{created.json()['id']}",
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
    response = await client.get("/v1/usuarios/yo", headers=forged)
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
        "/v1/organizaciones/mia", headers=identity_headers(org_a)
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
        "/v1/vinculos",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert created.status_code == 201, created.text
    link = created.json()
    assert link["requester_org_id"] == org_a["organization"]["id"]
    assert link["provider_org_id"] == org_b["organization"]["id"]
    assert link["status"] == "ACTIVE"

    duplicate = await client.post(
        "/v1/vinculos",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert duplicate.status_code == 409

    self_link = await client.post(
        "/v1/vinculos",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_a["organization"]["id"]},
    )
    assert self_link.status_code == 400

    listing_b = await client.get(
        "/v1/vinculos", headers=identity_headers(org_b)
    )
    assert listing_b.status_code == 200
    assert [item["id"] for item in listing_b.json()] == [link["id"]]

    operator = await client.post(
        "/v1/usuarios",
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
        "/v1/vinculos",
        headers=user_headers(operator.json()),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert forbidden.status_code == 403


async def test_organization_and_user_by_id(client):
    rent, workshop = [
        await register_organization(
            client, organization_name=name, organization_type=kind, email=f"admin@{name}.example.com"
        )
        for name, kind in (("renta", "RENTAL"), ("taller", "WORKSHOP"))
    ]
    rent_id, workshop_id = rent["organization"]["id"], workshop["organization"]["id"]
    assert rent_id.startswith("org-") and rent["user"]["id"].startswith("usr-")

    async def read(path, org):
        return await client.get(path, headers=identity_headers(org))

    assert (await read(f"/v1/organizaciones/{rent_id}", rent)).json()["name"] == "renta"
    assert (await read(f"/v1/organizaciones/{workshop_id}", rent)).status_code == 404  # sin vínculo

    link = await client.post(
        "/v1/vinculos", headers=identity_headers(rent), json={"provider_org_id": workshop_id}
    )
    assert link.status_code == 201 and link.json()["id"].startswith("lnk-")
    assert (await read(f"/v1/organizaciones/{workshop_id}", rent)).json()["name"] == "taller"
    assert (await read(f"/v1/organizaciones/{rent_id}", workshop)).json()["name"] == "renta"

    own = f"/v1/usuarios/{rent['user']['id']}"
    assert (await read(own, rent)).json()["id"] == rent["user"]["id"]
    assert (await read(own, workshop)).status_code == 404  # el vínculo no abre sus usuarios
