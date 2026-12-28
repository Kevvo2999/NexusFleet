"""WebSocket /ws/v1/estados y consultas REST con el ciclo de vida de la app."""

from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from app.main import app
from app.models import Base
from app.realtime.broadcast import LocalBroadcaster
from app.realtime.manager import ConnectionManager
from app.services.projector import process_event
from tests.helpers import ORG_OTHER, ORG_RENT, ORG_WASH, headers, incident_event, order_event, vehicle_event


@asynccontextmanager
async def fake_lifespan(application):
    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    manager = ConnectionManager(queue_size=8)
    application.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    application.state.connection_manager = manager
    application.state.broadcaster = LocalBroadcaster(manager)
    yield
    await engine.dispose()


@pytest.fixture
def tc(monkeypatch):
    monkeypatch.setattr(app.router, "lifespan_context", fake_lifespan)
    with TestClient(app) as client:
        yield client


def feed(tc, envelope) -> list[dict]:
    """Simula al consumidor: proyecta el evento y lo difunde."""

    async def run():
        messages = await process_event(app.state.session_factory, envelope)
        for message in messages:
            await app.state.broadcaster.publish(message)
        return messages

    return tc.portal.call(run)


def test_live_change_reaches_both_organizations(tc):
    with tc.websocket_connect("/ws/v1/estados", headers=headers(ORG_RENT)) as rent, \
         tc.websocket_connect("/ws/v1/estados", headers=headers(ORG_WASH, "OPERATOR")) as wash:
        assert rent.receive_json()["type"] == "hello"
        assert wash.receive_json()["type"] == "hello"

        feed(tc, order_event(1, "PENDING"))

        for ws in (rent, wash):
            message = ws.receive_json()
            assert message["type"] == "change"
            assert message["event"]["type"] == "orden.creada"
            assert message["event"]["data"]["status"] == "PENDING"


def test_other_organization_does_not_see_foreign_changes(tc):
    with tc.websocket_connect("/ws/v1/estados", headers=headers(ORG_OTHER)) as other:
        other.receive_json()  # hello
        feed(tc, order_event(1, "PENDING"))  # RentCar <-> Lavado
        feed(tc, vehicle_event(1, "AVAILABLE", org=ORG_OTHER))

        message = other.receive_json()
        assert message["event"]["entity"] == "vehiculo"  # lo primero que recibe es lo suyo


def test_reconnect_recovers_missed_changes_in_order(tc):
    feed(tc, order_event(1, "PENDING"))
    feed(tc, order_event(2, "ACCEPTED", "PENDING"))
    feed(tc, order_event(3, "IN_PROGRESS", "ACCEPTED"))

    with tc.websocket_connect("/ws/v1/estados?since=0", headers=headers(ORG_RENT)) as ws:
        assert ws.receive_json()["type"] == "hello"
        missed = [ws.receive_json() for _ in range(3)]
    assert [m["event"]["version"] for m in missed] == [1, 2, 3]
    last_seq = missed[-1]["seq"]

    with tc.websocket_connect(f"/ws/v1/estados?since={last_seq}", headers=headers(ORG_RENT)) as ws:
        assert ws.receive_json() == {"type": "hello", "organization_id": ORG_RENT, "last_seq": last_seq}
        feed(tc, order_event(4, "COMPLETED", "IN_PROGRESS"))
        assert ws.receive_json()["event"]["version"] == 4  # sin repetir los anteriores


def test_ping_pong(tc):
    with tc.websocket_connect("/ws/v1/estados", headers=headers()) as ws:
        ws.receive_json()
        ws.send_text("ping")
        assert ws.receive_text() == "pong"


def test_connection_without_identity_is_rejected(tc):
    with pytest.raises(WebSocketDisconnect) as exc:
        with tc.websocket_connect("/ws/v1/estados") as ws:
            ws.receive_json()
    assert exc.value.code == 1008


def test_snapshot_and_changes_are_scoped_to_organization(tc):
    feed(tc, vehicle_event(1, "AVAILABLE"))
    feed(tc, order_event(1, "PENDING"))
    feed(tc, order_event(2, "ACCEPTED", "PENDING"))
    feed(tc, incident_event(1, "REPORTED", provider=None))

    rent = tc.get("/v1/monitoreo/resumen", headers=headers(ORG_RENT)).json()
    wash = tc.get("/v1/monitoreo/resumen", headers=headers(ORG_WASH)).json()
    other = tc.get("/v1/monitoreo/resumen", headers=headers(ORG_OTHER)).json()

    assert rent["orders"][0]["status"] == "ACCEPTED" and rent["orders"][0]["role"] == "requester"
    assert len(rent["vehicles"]) == 1
    assert [i["status"] for i in rent["incidents"]] == ["REPORTED"] and wash["incidents"] == []
    assert wash["orders"][0]["role"] == "provider" and wash["vehicles"] == []
    assert other["orders"] == [] and other["vehicles"] == [] and other["incidents"] == []

    changes = tc.get("/v1/monitoreo/cambios?since=0", headers=headers(ORG_WASH)).json()["changes"]
    assert [c["event"]["version"] for c in changes] == [1, 2]
    assert tc.get("/v1/monitoreo/resumen").status_code == 401
