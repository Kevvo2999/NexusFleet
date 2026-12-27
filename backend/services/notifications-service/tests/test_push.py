"""Cliente de FCM contra un servidor falso y selección del modo de envío."""

import json
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import get_settings
from app.models import DeliveryStatus, Notification
from app.push.sender import (
    FcmSender,
    PermanentPushError,
    SimulatedSender,
    TransientPushError,
    build_sender,
)

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CREDENTIALS = {
    "project_id": "demo-proyecto",
    "client_email": "push@demo-proyecto.iam.gserviceaccount.com",
    "private_key": KEY.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode(),
}
NOTIFICATION = Notification(
    id="ntf-1", title="Título", body="Texto", event_type="orden.creada", entity_id="ord", entity_version=1
)


def make_sender(fcm_response: httpx.Response, calls: list, oauth_status: int = 200) -> FcmSender:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(oauth_status, json={"access_token": "abc", "expires_in": 3600})
        return fcm_response

    return FcmSender(CREDENTIALS, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_send_signs_assertion_and_reuses_access_token():
    calls: list[httpx.Request] = []
    sender = make_sender(httpx.Response(200, json={"name": "x"}), calls)

    for _ in range(2):
        assert await sender.send("tok", NOTIFICATION, 1) == DeliveryStatus.SENT

    assert [c.url.host for c in calls] == ["oauth2.googleapis.com"] + ["fcm.googleapis.com"] * 2
    assertion = parse_qs(calls[0].content.decode())["assertion"][0]
    claims = jwt.decode(
        assertion, KEY.public_key(), algorithms=["RS256"], audience="https://oauth2.googleapis.com/token"
    )
    assert claims["iss"] == CREDENTIALS["client_email"]
    assert calls[1].url.path == "/v1/projects/demo-proyecto/messages:send"
    assert calls[1].headers["Authorization"] == "Bearer abc"
    message = json.loads(calls[1].content)["message"]
    assert message["token"] == "tok" and message["android"]["notification"]["tag"] == "ntf-1"
    assert all(isinstance(value, str) for value in message["data"].values())  # lo exige FCM


def fcm_error(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"status": "X", "details": [{"errorCode": code}]}})


@pytest.mark.parametrize(
    ("status", "code", "unregistered"),
    [(404, "UNREGISTERED", True), (400, "INVALID_ARGUMENT", False), (403, "SENDER_ID_MISMATCH", False)],
)
async def test_permanent_errors(status, code, unregistered):
    with pytest.raises(PermanentPushError) as exc:
        await make_sender(fcm_error(status, code), []).send("tok", NOTIFICATION, 1)
    assert exc.value.unregistered is unregistered


@pytest.mark.parametrize(
    "response",
    [fcm_error(429, "QUOTA_EXCEEDED"), fcm_error(503, "UNAVAILABLE"), httpx.Response(502, text="<html>")],
)
async def test_transient_errors(response):
    with pytest.raises(TransientPushError):
        await make_sender(response, []).send("tok", NOTIFICATION, 1)


async def test_rejected_credentials_are_transient():
    with pytest.raises(TransientPushError):
        await make_sender(httpx.Response(200), [], oauth_status=400).send("tok", NOTIFICATION, 1)


async def test_mode_depends_on_credentials_file(tmp_path):
    path = tmp_path / "service-account.json"
    settings = get_settings().model_copy(update={"firebase_credentials_path": str(path)})
    assert isinstance(build_sender(settings), SimulatedSender)

    path.write_text(json.dumps(CREDENTIALS))
    sender = build_sender(settings)
    assert isinstance(sender, FcmSender)
    await sender.close()
