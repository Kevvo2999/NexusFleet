"""Datos y atajos de prueba."""

import hashlib

ORG_RENT = "org-aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ORG_WASH = "org-bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
ORG_SHOP = "org-dddddddd-dddd-4ddd-8ddd-dddddddddddd"
ORG_OTHER = "org-cccccccc-cccc-4ccc-8ccc-cccccccccccc"
USER = "usr-11111111-1111-4111-8111-111111111111"
ORDER_ID = "ord-0193f3a5-3c4d-7e5f-a06b-8c9d0e1f2a34"
VEHICLE_ID = "veh-0193f3a4-7c1e-7b2a-9d3f-5a6b7c8d9e01"
OTHER_VEHICLE_ID = "veh-0193f3a4-7c1e-7b2a-9d3f-5a6b7c8d9e02"
PHOTO = b"una foto"
SHA256 = hashlib.sha256(PHOTO).hexdigest()


def headers(org: str = ORG_RENT, role: str = "ADMIN", **extra: str) -> dict[str, str]:
    return {"X-User-Id": USER, "X-Org-Id": org, "X-User-Role": role, **extra}


def report(**changes) -> dict:
    return {
        "vehicle_id": VEHICLE_ID,
        "type": "DAMAGE",
        "severity": "HIGH",
        "title": "Rayón en la puerta",
        "description": "Puerta trasera izquierda",
        **changes,
    }


async def create(client, *, org: str = ORG_RENT, **changes) -> dict:
    response = await client.post("/v1/incidentes", json=report(**changes), headers=headers(org))
    assert response.status_code == 201, response.text
    return response.json()


async def move(client, incident_id: str, to_status: str, *, org: str = ORG_RENT, role: str = "ADMIN"):
    return await client.post(
        f"/v1/incidentes/{incident_id}/transicion",
        json={"to_status": to_status},
        headers=headers(org, role),
    )
