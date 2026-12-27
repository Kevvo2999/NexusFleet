"""ACK, reintentos de 1, 10 y 60 s y envío a la .dlq."""

import json
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.events.consumer import ATTEMPT_HEADER, EventConsumer
from app.models import DeliveryStatus, Device, PushDelivery
from app.push.sender import SimulatedSender
from sqlalchemy import select
from tests.helpers import ORG_WASH, USER_2, order_event


class FakeMessage:
    def __init__(self, body: bytes, attempt: int | None = None) -> None:
        self.body = body
        self.message_id = "m-1"
        self.headers = {} if attempt is None else {ATTEMPT_HEADER: attempt}
        self.outcome: list[str] = []

    async def ack(self):
        self.outcome.append("ack")

    async def nack(self, requeue):
        self.outcome.append("requeue" if requeue else "dlq")

    async def reject(self, requeue):
        self.outcome.append("requeue" if requeue else "dlq")


class FakeExchange:
    def __init__(self, fail: bool = False) -> None:
        self.published: list[tuple[str, int]] = []
        self.fail = fail

    async def publish(self, message, routing_key, timeout):
        if self.fail:
            raise ConnectionError
        self.published.append((routing_key, message.headers[ATTEMPT_HEADER]))


def make_consumer(session_factory, exchange):
    consumer = EventConsumer(get_settings(), session_factory, SimulatedSender())
    consumer._channel = SimpleNamespace(default_exchange=exchange)
    return consumer


async def add_failing_device(session_factory):
    async with session_factory() as s:
        s.add(Device(id="dev-1", token="demo-falla-99-x", platform="android",
                     user_id=USER_2, organization_id=ORG_WASH))
        await s.commit()


async def test_success_is_acked(session_factory):
    exchange, message = FakeExchange(), FakeMessage(json.dumps(order_event(1, "PENDING")).encode())
    await make_consumer(session_factory, exchange).handle_message(message)
    assert message.outcome == ["ack"] and exchange.published == []


async def test_retries_wait_1_10_60_seconds_then_dead_letter(session_factory):
    await add_failing_device(session_factory)
    exchange = FakeExchange()
    consumer = make_consumer(session_factory, exchange)
    body = json.dumps(order_event(1, "PENDING")).encode()

    outcomes = []
    for attempt in (None, 1, 2, 3):
        message = FakeMessage(body, attempt)
        await consumer.handle_message(message)
        outcomes += message.outcome

    assert outcomes == ["ack", "ack", "ack", "dlq"]
    queue = "nexus.notificaciones.eventos.reintento"
    assert exchange.published == [(f"{queue}.1s", 1), (f"{queue}.10s", 2), (f"{queue}.60s", 3)]
    async with session_factory() as s:
        delivery = (await s.scalars(select(PushDelivery))).one()
    assert (delivery.status, delivery.attempts) == (DeliveryStatus.FAILED, 4)


async def test_database_failure_is_retried(session_factory):
    def broken():
        raise ConnectionError

    exchange, message = FakeExchange(), FakeMessage(json.dumps(order_event(1, "PENDING")).encode())
    await make_consumer(broken, exchange).handle_message(message)
    assert message.outcome == ["ack"] and len(exchange.published) == 1


async def test_message_is_kept_when_retry_cannot_be_published(session_factory):
    await add_failing_device(session_factory)
    message = FakeMessage(json.dumps(order_event(1, "PENDING")).encode())
    await make_consumer(session_factory, FakeExchange(fail=True)).handle_message(message)
    assert message.outcome == ["requeue"]


@pytest.mark.parametrize(
    "body", [b"no es json", b"[]", b'{"id": "evt-1"}', b'{"id":"evt-1","type":"orden.creada","data":{}}']
)
async def test_invalid_message_goes_straight_to_dlq(session_factory, body):
    exchange, message = FakeExchange(), FakeMessage(body)
    await make_consumer(session_factory, exchange).handle_message(message)
    assert message.outcome == ["dlq"] and exchange.published == []
