"""Utilidades compartidas por las pruebas."""

from uuid import uuid4

ORG_A = "org-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
ORG_B = "org-bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
ORG_C = "org-cccccccc-cccc-cccc-cccc-cccccccccccc"
USER_A = "usr-11111111-1111-1111-1111-111111111111"
USER_B = "usr-22222222-2222-2222-2222-222222222222"
USER_C = "usr-33333333-3333-3333-3333-333333333333"


def identity_headers(
    *,
    organization_id: str = ORG_A,
    user_id: str = USER_A,
    role: str = "ADMIN",
) -> dict[str, str]:
    return {
        "X-User-Id": user_id,
        "X-Org-Id": organization_id,
        "X-User-Role": role,
    }


def new_vehicle_id() -> str:
    return f"veh-{uuid4()}"


def add_vehicle(
    upstreams,
    *,
    organization_id: str = ORG_A,
    status: str = "AVAILABLE",
) -> str:
    vehicle_id = new_vehicle_id()
    upstreams.vehicles.add_vehicle(
        vehicle_id,
        organization_id=organization_id,
        status=status,
    )
    return vehicle_id


async def create_request(
    client,
    *,
    vehicle_id: str,
    provider_org_id: str = ORG_B,
    service_type: str = "WASH",
    organization_id: str = ORG_A,
    user_id: str = USER_A,
    role: str = "ADMIN",
    notes: str | None = "Solicitud de prueba",
) -> dict:
    response = await client.post(
        "/v1/ordenes",
        headers=identity_headers(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
        ),
        json={
            "vehicle_id": vehicle_id,
            "provider_org_id": provider_org_id,
            "type": service_type,
            "notes": notes,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def transition(
    client,
    request_id: str,
    to_status: str,
    *,
    organization_id: str = ORG_B,
    user_id: str = USER_B,
    role: str = "OPERATOR",
    comment: str | None = None,
):
    return await client.post(
        f"/v1/ordenes/{request_id}/transicion",
        headers=identity_headers(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
        ),
        json={"to_status": to_status, "comment": comment},
    )
