"""Hash de contraseñas y emisión/validación de JWT."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings
from app.core.ids import parse_id
from app.models import User, UserRole

settings = get_settings()
_hasher = PasswordHasher()

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"


class TokenError(Exception):
    """Token ausente, inválido, expirado o de un tipo incorrecto."""


def hash_password(password: str) -> str:
    """Devuelve un hash Argon2; nunca se guarda la contraseña en claro."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Comprueba una contraseña contra su hash sin propagar detalles."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def _base_claims(user: User, token_type: str, expires_delta: timedelta) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    return {
        "sub": str(user.id),
        "user_id": str(user.id),
        "organization_id": str(user.organization_id),
        "role": user.role.value,
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": uuid.uuid4().hex,
    }


def _encode(claims: dict[str, Any]) -> str:
    return jwt.encode(
        claims,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def create_access_token(user: User) -> str:
    claims = _base_claims(
        user,
        ACCESS_TOKEN_TYPE,
        timedelta(minutes=settings.access_token_minutes),
    )
    return _encode(claims)


def create_refresh_token(user: User) -> str:
    claims = _base_claims(
        user,
        REFRESH_TOKEN_TYPE,
        timedelta(days=settings.refresh_token_days),
    )
    return _encode(claims)


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Valida firma, expiración y tipo del token."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Token inválido") from exc

    if payload.get("type") != expected_type:
        raise TokenError("Tipo de token inválido")

    try:
        parse_id("usr", payload["sub"])
        parse_id("org", payload["organization_id"])
        UserRole(payload["role"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("Contenido del token inválido") from exc

    return payload


def access_token_expires_in() -> int:
    return settings.access_token_minutes * 60
