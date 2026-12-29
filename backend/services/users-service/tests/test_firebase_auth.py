"""Pruebas del intercambio de ID token de Firebase por JWT propios (A2).

No se llama a Google: se genera un par de claves RSA local y se sustituye la
resolución de la clave pública, de modo que la firma se valida de verdad.
"""

import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select

from app.core import firebase
from app.core.config import get_settings
from app.core.security import decode_token
from app.models import User
from tests.helpers import DEFAULT_PASSWORD, login, register_organization

PROJECT_ID = "nexus-test-project"
ADMIN_EMAIL = "admin@renta-norte.example.com"

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def fake_google_keys(monkeypatch):
    monkeypatch.setattr(
        firebase, "_resolve_signing_key", lambda token: _PRIVATE_KEY.public_key()
    )


def make_firebase_token(
    *,
    uid: str = "firebase-uid-123",
    email: str | None = ADMIN_EMAIL,
    email_verified: bool = True,
    audience: str = PROJECT_ID,
    issuer: str | None = None,
    expires_in: int = 3600,
    key=_PRIVATE_KEY,
) -> str:
    now = int(time.time())
    claims = {
        "iss": issuer or f"https://securetoken.google.com/{audience}",
        "aud": audience,
        "sub": uid,
        "user_id": uid,
        "auth_time": now - 10,
        "iat": now - 10,
        "exp": now + expires_in,
    }
    if email is not None:
        claims["email"] = email
        claims["email_verified"] = email_verified
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})


async def firebase_login(client, token: str):
    return await client.post("/v1/auth/firebase", json={"id_token": token})


async def test_first_login_links_existing_user_by_email(client, session_factory):
    body = await register_organization(client)

    response = await firebase_login(client, make_firebase_token())

    assert response.status_code == 200, response.text
    tokens = response.json()
    assert tokens["expires_in"] == 15 * 60
    assert tokens["refresh_token"]

    claims = decode_token(tokens["access_token"], expected_type="access")
    assert claims["user_id"] == body["user"]["id"]
    assert claims["organization_id"] == body["organization"]["id"]
    assert claims["role"] == "ADMIN"

    async with session_factory() as session:
        user = (
            await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        ).scalar_one()
        assert user.firebase_uid == "firebase-uid-123"


async def test_later_logins_use_uid_even_if_email_changes(client):
    await register_organization(client)
    assert (await firebase_login(client, make_firebase_token())).status_code == 200

    response = await firebase_login(
        client, make_firebase_token(email="nuevo-correo@example.com")
    )

    assert response.status_code == 200


async def test_password_login_still_works_after_linking(client):
    await register_organization(client)
    await firebase_login(client, make_firebase_token())

    tokens = await login(client, ADMIN_EMAIL, DEFAULT_PASSWORD)

    assert tokens["access_token"]


async def test_unknown_firebase_user_is_rejected(client):
    await register_organization(client)

    response = await firebase_login(
        client,
        make_firebase_token(uid="otro-uid", email="desconocido@example.com"),
    )

    assert response.status_code == 401


async def test_unverified_email_is_not_linked(client):
    await register_organization(client)

    response = await firebase_login(client, make_firebase_token(email_verified=False))

    assert response.status_code == 401


async def test_email_already_linked_to_other_uid_is_rejected(client):
    await register_organization(client)
    await firebase_login(client, make_firebase_token(uid="uid-original"))

    response = await firebase_login(client, make_firebase_token(uid="uid-intruso"))

    assert response.status_code == 401


async def test_inactive_user_is_rejected(client, session_factory):
    await register_organization(client)
    async with session_factory() as session:
        user = (
            await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        ).scalar_one()
        user.is_active = False
        await session.commit()

    response = await firebase_login(client, make_firebase_token())

    assert response.status_code == 401


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"audience": "otro-proyecto"},
        {"issuer": "https://securetoken.google.com/otro-proyecto"},
        {"expires_in": -3600},
        {"key": _OTHER_KEY},
    ],
    ids=["audiencia", "emisor", "expirado", "firma"],
)
async def test_invalid_tokens_are_rejected(client, token_kwargs):
    await register_organization(client)

    response = await firebase_login(client, make_firebase_token(**token_kwargs))

    assert response.status_code == 401


async def test_unconfigured_project_returns_503(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "firebase_project_id", None)

    response = await firebase_login(client, make_firebase_token(uid=str(uuid.uuid4())))

    assert response.status_code == 503
