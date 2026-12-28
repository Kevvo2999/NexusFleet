"""Pruebas de sucursales."""

import pytest_asyncio

from tests.helpers import DEFAULT_PASSWORD, identity_headers, register_organization


@pytest_asyncio.fixture
async def orgs(client):
    return [
        await register_organization(
            client, organization_name=name, email=f"admin@{name}.example.com"
        )
        for name in ("renta-a", "renta-b")
    ]


async def add(client, org, name):
    return await client.post(
        "/v1/sucursales", json={"name": name}, headers=identity_headers(org)
    )


async def test_name_is_unique_only_inside_its_organization(client, orgs):
    first = await add(client, orgs[0], "  Quito   Norte ")
    assert first.status_code == 201
    assert first.json()["name"] == "Quito Norte" and first.json()["id"].startswith("suc-")

    assert (await add(client, orgs[0], "QUITO NORTE")).status_code == 409
    assert (await add(client, orgs[1], "Quito Norte")).status_code == 201
    assert (await add(client, orgs[0], "   ")).status_code == 422


async def test_rename_and_deactivate_keep_the_id(client, orgs):
    headers = identity_headers(orgs[0])
    branch = (await add(client, orgs[0], "Norte")).json()
    await add(client, orgs[0], "Sur")
    path = f"/v1/sucursales/{branch['id']}"

    assert (await client.patch(path, json={"name": "sur"}, headers=headers)).status_code == 409
    renamed = await client.patch(
        path, json={"name": "Quito Norte", "is_active": False}, headers=headers
    )
    assert renamed.json()["id"] == branch["id"] and renamed.json()["name"] == "Quito Norte"
    active = await client.get("/v1/sucursales?active=true", headers=headers)
    assert [b["name"] for b in active.json()] == ["Sur"]
    assert len((await client.get("/v1/sucursales", headers=headers)).json()) == 2


async def test_other_organization_cannot_see_or_change_it(client, orgs):
    branch = (await add(client, orgs[0], "Norte")).json()
    path, other = f"/v1/sucursales/{branch['id']}", identity_headers(orgs[1])

    assert (await client.get(path, headers=other)).status_code == 404
    assert (await client.patch(path, json={"name": "X"}, headers=other)).status_code == 404
    assert (await client.get("/v1/sucursales", headers=other)).json() == []


async def test_only_admin_changes_branches(client, orgs):
    created = await client.post(
        "/v1/usuarios",
        headers=identity_headers(orgs[0]),
        json={
            "full_name": "Supervisor", "email": "sup@renta-a.example.com",
            "password": DEFAULT_PASSWORD, "role": "SUPERVISOR",
        },
    )
    headers = {
        "X-User-Id": created.json()["id"],
        "X-Org-Id": orgs[0]["organization"]["id"],
        "X-User-Role": "SUPERVISOR",
    }
    denied = await client.post("/v1/sucursales", json={"name": "Norte"}, headers=headers)
    assert denied.status_code == 403
    assert (await client.get("/v1/sucursales", headers=headers)).status_code == 200


async def test_internal_resolve_is_idempotent_and_get_checks_the_owner(client, orgs):
    org, other = (o["organization"]["id"] for o in orgs)

    async def resolve(name, organization_id=org):
        return await client.post(
            "/internal/branches/resolve", json={"organization_id": organization_id, "name": name}
        )

    first, again = await resolve("Quito Norte"), await resolve("quito norte")
    assert first.status_code == 200 and first.json()["id"] == again.json()["id"]
    gone = "org-99999999-9999-9999-9999-999999999999"
    assert (await resolve("Norte", gone)).status_code == 404

    path = f"/internal/branches/{first.json()['id']}"
    assert (await client.get(path, params={"organization_id": org})).status_code == 200
    assert (await client.get(path, params={"organization_id": other})).status_code == 404
