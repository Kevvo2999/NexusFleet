"""API de avisos y dispositivos: aislamiento, lectura por usuario y paginación."""

from app.services.notifier import store_event
from tests.helpers import ORG_OTHER, ORG_RENT, ORG_WASH, USER, USER_2, headers, order_event


async def seed(session_factory):
    await store_event(session_factory, order_event(1, "PENDING"))
    await store_event(session_factory, order_event(2, "ACCEPTED", "PENDING"))
    await store_event(session_factory, order_event(3, "IN_PROGRESS", "ACCEPTED"))


async def test_list_is_scoped_and_paginated(client, session_factory):
    await seed(session_factory)

    first = (await client.get("/v1/notificaciones?limit=2", headers=headers(ORG_RENT))).json()
    assert [n["version"] for n in first["notifications"]] == [3, 2]
    rest = (
        await client.get(f"/v1/notificaciones?before={first['next_before']}", headers=headers(ORG_RENT))
    ).json()
    assert [n["version"] for n in rest["notifications"]] == [1] and rest["next_before"] is None
    other = (await client.get("/v1/notificaciones", headers=headers(ORG_OTHER))).json()
    assert other == {"notifications": [], "unread": 0, "next_before": None}
    assert (await client.get("/v1/notificaciones")).status_code == 401


async def test_read_state_belongs_to_each_user(client, session_factory):
    await seed(session_factory)
    mine, colleague = headers(ORG_WASH, USER), headers(ORG_WASH, USER_2)
    newest = (await client.get("/v1/notificaciones", headers=mine)).json()["notifications"][0]["id"]

    for _ in range(2):  # idempotente
        assert (await client.post(f"/v1/notificaciones/{newest}/leida", headers=mine)).status_code == 204
    assert (await client.get("/v1/notificaciones?unread=true", headers=mine)).json()["unread"] == 2
    assert (await client.get("/v1/notificaciones", headers=colleague)).json()["unread"] == 3

    assert (await client.post("/v1/notificaciones/leidas", headers=mine)).status_code == 204
    assert (await client.get("/v1/notificaciones?unread=true", headers=mine)).json()["notifications"] == []


async def test_cannot_read_foreign_notification(client, session_factory):
    await seed(session_factory)
    foreign = (await client.get("/v1/notificaciones", headers=headers(ORG_RENT))).json()
    path = f"/v1/notificaciones/{foreign['notifications'][0]['id']}"
    assert (await client.post(f"{path}/leida", headers=headers(ORG_OTHER))).status_code == 404
    assert (await client.get(path, headers=headers(ORG_OTHER))).status_code == 404


async def test_single_notification_shows_if_the_user_read_it(client, session_factory):
    await seed(session_factory)
    newest = (await client.get("/v1/notificaciones", headers=headers())).json()["notifications"][0]
    path = f"/v1/notificaciones/{newest['id']}"

    assert (await client.get(path, headers=headers())).json() == newest
    await client.post(f"{path}/leida", headers=headers())
    assert (await client.get(path, headers=headers())).json()["read"] is True


async def test_device_registration_is_idempotent_and_moves_between_users(client):
    body = {"token": "token-de-prueba", "platform": "android"}
    first = await client.post("/v1/dispositivos", json=body, headers=headers(ORG_RENT, USER))
    again = await client.post("/v1/dispositivos", json=body, headers=headers(ORG_RENT, USER))
    assert first.status_code == 200 and first.json()["id"] == again.json()["id"]

    await client.post("/v1/dispositivos", json=body, headers=headers(ORG_WASH, USER_2))
    assert (await client.get("/v1/dispositivos", headers=headers(ORG_RENT, USER))).json() == []

    path = f"/v1/dispositivos/{first.json()['id']}"
    assert (await client.delete(path, headers=headers(ORG_RENT, USER))).status_code == 404
    assert (await client.delete(path, headers=headers(ORG_WASH, USER_2))).status_code == 204
