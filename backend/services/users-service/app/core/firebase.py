"""Validación de ID tokens emitidos por Firebase Authentication.

Firebase actúa como proveedor de identidad federado: el cliente (Angular o
Flutter) inicia sesión con Firebase y envía su ID token. Este módulo lo valida
localmente con las claves públicas de Google (JWKS), sin llamar a Firebase en
cada petición, siguiendo las reglas oficiales de verificación:

- Algoritmo RS256 y clave pública identificada por ``kid``.
- ``aud`` igual al ID del proyecto y ``iss`` igual a
  ``https://securetoken.google.com/<proyecto>``.
- ``exp`` en el futuro, ``iat`` y ``auth_time`` en el pasado.
- ``sub`` (UID de Firebase) no vacío.
"""

import asyncio
import time
from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import get_settings

# Tolerancia de reloj entre nodos (Sección 4.1 del documento de diseño).
CLOCK_SKEW_SECONDS = 60


class FirebaseTokenError(Exception):
    """El ID token no es válido, expiró o pertenece a otro proyecto."""


class FirebaseUnavailableError(Exception):
    """Firebase no está configurado o no se pudieron obtener sus claves."""


@lru_cache
def _jwks_client() -> PyJWKClient:
    # Las claves de Google rotan cada pocas horas; PyJWKClient las guarda en
    # caché para no descargarlas en cada inicio de sesión.
    return PyJWKClient(
        get_settings().firebase_jwks_url,
        cache_keys=True,
        lifespan=3600,
    )


def _resolve_signing_key(token: str) -> Any:
    """Devuelve la clave pública que firmó el token (sustituible en pruebas)."""
    try:
        return _jwks_client().get_signing_key_from_jwt(token).key
    except jwt.PyJWKClientConnectionError as exc:
        raise FirebaseUnavailableError("No se pudieron obtener las claves de Google.") from exc
    except jwt.PyJWKClientError as exc:
        raise FirebaseTokenError("Clave de firma desconocida.") from exc
    except jwt.PyJWTError as exc:
        raise FirebaseTokenError("Token malformado.") from exc


def _verify_sync(token: str) -> dict[str, Any]:
    project_id = get_settings().firebase_project_id
    if not project_id:
        raise FirebaseUnavailableError("FIREBASE_PROJECT_ID no está configurado.")

    key = _resolve_signing_key(token)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=project_id,
            issuer=f"https://securetoken.google.com/{project_id}",
            leeway=CLOCK_SKEW_SECONDS,
            options={"require": ["exp", "iat", "aud", "iss", "sub", "auth_time"]},
        )
    except jwt.PyJWTError as exc:
        raise FirebaseTokenError("ID token de Firebase inválido.") from exc

    if not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
        raise FirebaseTokenError("ID token sin UID.")
    if claims["auth_time"] > time.time() + CLOCK_SKEW_SECONDS:
        raise FirebaseTokenError("auth_time en el futuro.")

    return claims


async def verify_id_token(token: str) -> dict[str, Any]:
    """Valida el token sin bloquear el bucle de eventos (la descarga de JWKS es síncrona)."""
    return await asyncio.to_thread(_verify_sync, token)
