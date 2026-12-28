"""Envío push por Firebase Cloud Messaging (API HTTP v1) o simulado.

Un envío termina de tres formas:
- Aceptado: ``send`` devuelve el estado final (SENT o SIMULATED).
- ``PermanentPushError``: reintentar no sirve (token inválido o dado de baja).
- ``TransientPushError``: fallo temporal; se reintenta más tarde.
"""

import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Protocol

import httpx
import jwt

from app.core.config import Settings
from app.models import DeliveryStatus, Notification

logger = logging.getLogger("app.push")

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"
# El resto de errores (429, 5xx, credenciales...) se reintenta y acaba en la
# .dlq: así se puede reenviar cuando se corrija la causa.
PERMANENT_CODES = {"UNREGISTERED", "INVALID_ARGUMENT", "SENDER_ID_MISMATCH"}


class TransientPushError(Exception):
    """Fallo temporal: FCM saturado, sin red, credencial rechazada..."""


class PermanentPushError(Exception):
    def __init__(self, reason: str, *, unregistered: bool = False) -> None:
        super().__init__(reason)
        self.unregistered = unregistered


class PushSender(Protocol):
    mode: str

    async def send(self, token: str, notification: Notification, attempt: int) -> DeliveryStatus: ...

    async def close(self) -> None: ...


class SimulatedSender:
    """Sustituye a FCM en desarrollo; el token decide el resultado.

    - ``demo-falla-N-...``: falla las primeras N veces y después funciona.
    - ``demo-baja-...``: se comporta como una app desinstalada.
    """

    mode = "simulado"

    async def send(self, token: str, notification: Notification, attempt: int) -> DeliveryStatus:
        if token.startswith("demo-baja-"):
            raise PermanentPushError("UNREGISTERED", unregistered=True)
        match = re.match(r"demo-falla-(\d+)-", token)
        if match and attempt <= int(match.group(1)):
            raise TransientPushError("UNAVAILABLE (simulado)")
        return DeliveryStatus.SIMULATED

    async def close(self) -> None:
        return None


class FcmSender:
    mode = "fcm"

    def __init__(self, credentials: dict, client: httpx.AsyncClient) -> None:
        self._credentials = credentials
        self._client = client
        self._url = (
            f"https://fcm.googleapis.com/v1/projects/{credentials['project_id']}/messages:send"
        )
        self._access_token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def _get_access_token(self) -> str:
        """Cambia un JWT firmado por la cuenta de servicio por un token OAuth 2.0."""
        async with self._lock:
            if self._access_token and time.time() < self._expires_at - 60:
                return self._access_token
            now = int(time.time())
            assertion = jwt.encode(
                {
                    "iss": self._credentials["client_email"],
                    "scope": FCM_SCOPE,
                    "aud": TOKEN_URL,
                    "iat": now,
                    "exp": now + 3600,
                },
                self._credentials["private_key"],
                algorithm="RS256",
            )
            response = await self._client.post(
                TOKEN_URL,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
            )
            if response.status_code != 200:
                raise TransientPushError(f"OAuth HTTP {response.status_code}")
            body = response.json()
            self._access_token = body["access_token"]
            self._expires_at = time.time() + int(body["expires_in"])
            return self._access_token

    async def send(self, token: str, notification: Notification, attempt: int) -> DeliveryStatus:
        message = {
            "message": {
                "token": token,
                "notification": {"title": notification.title, "body": notification.body},
                "data": {
                    "notification_id": notification.id,
                    "event_type": notification.event_type,
                    "entity_id": notification.entity_id,
                    "version": str(notification.entity_version),
                },
                # Si el mismo aviso llega dos veces, el teléfono lo reemplaza.
                "android": {"priority": "HIGH", "notification": {"tag": notification.id}},
            }
        }
        try:
            access_token = await self._get_access_token()
            response = await self._client.post(
                self._url, json=message, headers={"Authorization": f"Bearer {access_token}"}
            )
        except httpx.HTTPError as exc:
            raise TransientPushError(type(exc).__name__) from exc

        if response.status_code == 200:
            return DeliveryStatus.SENT
        code = _error_code(response)
        if response.status_code == 401:
            self._access_token = None  # se pide uno nuevo en el próximo intento
        if code in PERMANENT_CODES:
            raise PermanentPushError(code, unregistered=code == "UNREGISTERED")
        raise TransientPushError(code)

    async def close(self) -> None:
        await self._client.aclose()


def _error_code(response: httpx.Response) -> str:
    try:
        error = response.json()["error"]
        for detail in error.get("details", []):
            if "errorCode" in detail:
                return str(detail["errorCode"])
        return str(error["status"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return f"HTTP {response.status_code}"


def build_sender(settings: Settings) -> PushSender:
    path = Path(settings.firebase_credentials_path)
    if not path.is_file():
        logger.warning(
            "Sin cuenta de servicio de Firebase: envío push simulado",
            extra={"event": "push_mode", "push_mode": SimulatedSender.mode},
        )
        return SimulatedSender()
    credentials = json.loads(path.read_text(encoding="utf-8"))
    logger.info("Envío push por FCM", extra={"event": "push_mode", "push_mode": FcmSender.mode})
    return FcmSender(credentials, httpx.AsyncClient(timeout=settings.fcm_timeout_seconds))
