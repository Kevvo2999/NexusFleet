"""Utilidades compartidas por las pruebas."""

ORG_A = "org-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
ORG_B = "org-bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
USER_A = "usr-11111111-1111-1111-1111-111111111111"
USER_B = "usr-22222222-2222-2222-2222-222222222222"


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


def vehicle_payload(**overrides) -> dict:
    payload = {
        "plate": "ABC-123",
        "brand": "Toyota",
        "model": "Corolla",
        "year": 2022,
        "branch": "Centro",
    }
    payload.update(overrides)
    return payload
