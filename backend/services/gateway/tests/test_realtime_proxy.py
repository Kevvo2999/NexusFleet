"""Proxy de Monitoreo: REST protegido, WebSocket con token y página de demo."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from tests.conftest import make_token


async def test_monitoring_snapshot_requires_token(client, monitoring_upstream):
    response = await client.get("/v1/monitoreo/resumen")

    assert response.status_code == 401
    assert monitoring_upstream.calls == []


async def test_monitoring_snapshot_forwards_identity(client, monitoring_upstream):
    token = make_token(organization_id="44444444-4444-4444-4444-444444444444", role="SUPERVISOR")

    response = await client.get(
        "/v1/monitoreo/resumen",
        headers={"Authorization": f"Bearer {token}", "X-Org-Id": "99999999-9999-9999-9999-999999999999"},
    )

    assert response.status_code == 200
    assert monitoring_upstream.calls[0]["path"] == "/v1/monitoreo/resumen"
    assert monitoring_upstream.headers["x-org-id"] == "44444444-4444-4444-4444-444444444444"
    assert monitoring_upstream.headers["x-user-role"] == "SUPERVISOR"


@pytest.mark.parametrize(
    "query",
    ["", "?token=no-es-un-jwt", f"?token={make_token(token_type='refresh')}", f"?token={make_token(expires_in=-60)}"],
    ids=["sin-token", "token-invalido", "refresh-token", "expirado"],
)
def test_websocket_rejects_missing_or_invalid_token(query):
    with TestClient(app) as tc:
        with pytest.raises(WebSocketDisconnect) as exc:
            with tc.websocket_connect(f"/ws/v1/estados{query}") as ws:
                ws.receive_text()
    assert exc.value.code == 1008


def test_websocket_closes_when_monitoring_is_down():
    with TestClient(app) as tc:
        with tc.websocket_connect(f"/ws/v1/estados?token={make_token()}") as ws:
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_text()
    assert exc.value.code == 1013


def test_demo_page_is_served():
    with TestClient(app) as tc:
        response = tc.get("/demo/monitor")
    assert response.status_code == 200
    assert "NEXUS" in response.text and "/ws/v1/estados" in response.text
