"""Proxy WebSocket ``/ws/v1/estados`` hacia monitoring-service.

Los navegadores no permiten cabeceras personalizadas en un WebSocket, así que
el access token llega como parámetro ``token``. El gateway lo valida igual que
en REST y abre la conexión interna con las cabeceras de identidad; el cliente
nunca puede inyectar ``X-User-Id``, ``X-Org-Id`` ni ``X-User-Role``.
"""

import asyncio
import contextlib
import logging
from urllib.parse import urlencode

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from app.core.config import get_settings
from app.core.security import AuthError, authenticate

logger = logging.getLogger("app.realtime_proxy")
router = APIRouter()

POLICY_VIOLATION = 1008
TRY_AGAIN_LATER = 1013


def _upstream_url(since: int | None) -> str:
    base = get_settings().monitoring_service_url.replace("http://", "ws://", 1).replace(
        "https://", "wss://", 1
    )
    query = f"?{urlencode({'since': since})}" if since is not None else ""
    return f"{base}/ws/v1/estados{query}"


@router.websocket("/ws/v1/estados")
async def estados(websocket: WebSocket, token: str | None = None, since: int | None = None) -> None:
    try:
        identity = authenticate(f"Bearer {token}" if token else None)
    except AuthError:
        await websocket.close(code=POLICY_VIOLATION)
        return

    await websocket.accept()
    headers = {
        "X-User-Id": identity.user_id,
        "X-Org-Id": identity.organization_id,
        "X-User-Role": identity.role,
        "X-Request-ID": getattr(websocket.state, "request_id", "") or "",
    }

    try:
        upstream = await connect(
            _upstream_url(since),
            additional_headers=headers,
            open_timeout=5,
            proxy=None,  # conexión interna: ignora HTTP(S)_PROXY del entorno
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Monitoreo no disponible para tiempo real",
            extra={"event": "upstream_unavailable", "upstream": "monitoring-service",
                   "error_type": type(exc).__name__},
        )
        await websocket.close(code=TRY_AGAIN_LATER)
        return

    close_code = 1000

    async def client_to_upstream() -> None:
        while True:
            await upstream.send(await websocket.receive_text())

    async def upstream_to_client() -> None:
        nonlocal close_code
        try:
            async for message in upstream:
                if isinstance(message, bytes):
                    await websocket.send_bytes(message)
                else:
                    await websocket.send_text(message)
        except ConnectionClosed:
            pass
        close_code = upstream.close_code or 1000

    tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, ConnectionClosed):
                await task
        await upstream.close()
        with contextlib.suppress(Exception):
            await websocket.close(code=close_code if close_code in (1000, 1008, 1013) else 1011)
