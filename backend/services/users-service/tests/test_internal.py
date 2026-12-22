"""Pruebas del endpoint interno de comprobación de vínculos."""

from tests.helpers import identity_headers, register_organization


async def test_internal_link_check_reports_active_link(client):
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

    missing = await client.get(
        "/internal/organization-links/check",
        params={
            "requester": org_a["organization"]["id"],
            "provider": org_b["organization"]["id"],
        },
    )
    assert missing.status_code == 200
    assert missing.json() == {"linked": False}

    created = await client.post(
        "/organization-links",
        headers=identity_headers(org_a),
        json={"provider_org_id": org_b["organization"]["id"]},
    )
    assert created.status_code == 201

    found = await client.get(
        "/internal/organization-links/check",
        params={
            "requester": org_a["organization"]["id"],
            "provider": org_b["organization"]["id"],
        },
    )
    assert found.status_code == 200
    assert found.json() == {"linked": True}
