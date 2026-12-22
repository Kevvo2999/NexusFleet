"""Validación del JWT de acceso en el gateway."""

from dataclasses import dataclass

import jwt

from app.core.config import get_settings

settings = get_settings()

# Rutas de users-service accesibles sin token (el resto queda protegido).
PUBLIC_ROUTES: set[tuple[str, str]] = {
    ("POST", "auth/register-organization"),
    ("POST", "auth/login"),
    ("POST", "auth/firebase"),
    ("POST", "auth/refresh"),
    ("GET", "health"),
}

VALID_ROLES = {"ADMIN", "SUPERVISOR", "OPERATOR", "TECHNICIAN"}

# Cabeceras de identidad que el gateway nunca debe aceptar desde el cliente.
IDENTITY_HEADERS = ("X-User-Id", "X-Org-Id", "X-User-Role")


class AuthError(Exception):
    """Token ausente, inválido, expirado o de tipo incorrecto."""


@dataclass(frozen=True)
class UserClaims:
    user_id: str
    organization_id: str
    role: str


def is_public(method: str, path: str) -> bool:
    return (method.upper(), path.strip("/")) in PUBLIC_ROUTES


def authenticate(authorization: str | None) -> UserClaims:
    if not authorization:
        raise AuthError("Falta el token de acceso.")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthError("Esquema de autorización no válido.")

    try:
        payload = jwt.decode(
            token.strip(),
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise AuthError("Token inválido o expirado.") from exc

    if payload.get("type") != "access":
        raise AuthError("Se requiere un token de acceso.")

    user_id = payload.get("user_id")
    organization_id = payload.get("organization_id")
    role = payload.get("role")
    if not user_id or not organization_id or role not in VALID_ROLES:
        raise AuthError("Token inválido o expirado.")

    return UserClaims(
        user_id=str(user_id),
        organization_id=str(organization_id),
        role=str(role),
    )
