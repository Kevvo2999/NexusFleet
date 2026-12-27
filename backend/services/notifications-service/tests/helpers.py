"""Constructores de eventos de prueba con el mismo sobre que publican los servicios."""

from app.events.ids import new_id

ORG_RENT = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
ORG_WASH = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
ORG_OTHER = "cccccccc-cccc-cccc-cccc-cccccccccccc"
USER = "11111111-1111-1111-1111-111111111111"
USER_2 = "22222222-2222-2222-2222-222222222222"
ORDER_ID = "0193f3a5-3c4d-7e5f-a06b-8c9d0e1f2a34"
VEHICLE_ID = "0193f3a4-7c1e-7b2a-9d3f-5a6b7c8d9e01"


def headers(org: str = ORG_RENT, user: str = USER, role: str = "ADMIN") -> dict[str, str]:
    return {"X-User-Id": user, "X-Org-Id": org, "X-User-Role": role}


def order_event(version: int, status: str, previous: str | None = None, *, lc: int = 1,
                order_id: str = ORDER_ID, requester: str = ORG_RENT, provider: str = ORG_WASH,
                actor: str | None = None) -> dict:
    data = {
        "order_id": order_id,
        "vehicle_id": VEHICLE_ID,
        "requester_org_id": requester,
        "provider_org_id": provider,
        "type": "WASH",
        "status": status,
    }
    if previous:
        data.update({"from_status": previous, "to_status": status, "changed_by": actor})
    else:
        data["created_by"] = actor
    return {
        "id": new_id("evt"),
        "type": "orden.estado-cambiado" if previous else "orden.creada",
        "source": "services-service",
        "time": "2026-12-22T17:00:00+00:00",
        "org": requester,
        "entityversion": version,
        "lc": lc,
        "cor": new_id("cor"),
        "data": data,
    }
