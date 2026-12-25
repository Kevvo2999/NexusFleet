"""Canal de tiempo real ``/ws/v1/estados`` (Sección 3.1 del documento de diseño).

Protocolo (mensajes JSON):
- Servidor → ``{"type": "hello", "last_seq": n}`` al conectar.
- Servidor → ``{"type": "change", "seq": n, "event": {...}}`` por cada cambio.
- Servidor → ``{"type": "resync"}`` si el cliente se perdió demasiados cambios
  y debe pedir ``/snapshot`` de nuevo.
- Cliente  → ``"ping"`` (opcional); el servidor responde ``"pong"``.

Reconexión sin pérdida: el cliente envía ``?since=<último seq visto>`` y recibe
los cambios posteriores antes de los nuevos. La conexión se registra ANTES de
leer el atrasado, así que nada se pierde entre ambos pasos; los repetidos se
descartan por seq.
"""

import asyncio
import contextlib
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.deps import parse_identity
from app.models import StateChange
from app.realtime.manager import ConnectionManager
from app.services.projector import change_message

logger = logging.getLogger("app.realtime")
router = APIRouter()

POLICY_VIOLATION = 1008
TRY_AGAIN_LATER = 1013


@router.websocket("/ws/v1/estados")
async def estados(websocket: WebSocket, since: int | None = None) -> None:
    identity = parse_identity(
        websocket.headers.get("x-user-id"),
        websocket.headers.get("x-org-id"),
        websocket.headers.get("x-user-role"),
    )
    if identity is None:
        await websocket.close(code=POLICY_VIOLATION)
        return

    await websocket.accept()
    manager: ConnectionManager = websocket.app.state.connection_manager
    settings = get_settings()
    org = identity.organization_id
    connection = manager.register(org)
    logger.info(
        "Cliente de tiempo real conectado",
        extra={"event": "ws_connected", "connections": manager.count},
    )

    try:
        async with websocket.app.state.session_factory() as session:
            if since is None:
                last_seq = (
                    await session.execute(
                        select(func.max(StateChange.seq)).where(StateChange.organization_id == org)
                    )
                ).scalar_one_or_none() or 0
                backlog = []
            else:
                last_seq = since
                backlog = (
                    await session.execute(
                        select(StateChange)
                        .where(StateChange.organization_id == org, StateChange.seq > since)
                        .order_by(StateChange.seq)
                        .limit(settings.ws_backlog_limit + 1)
                    )
                ).scalars().all()

        if len(backlog) > settings.ws_backlog_limit:
            await websocket.send_json({"type": "resync", "reason": "demasiados cambios pendientes"})
            backlog = backlog[: settings.ws_backlog_limit]

        await websocket.send_json({"type": "hello", "organization_id": org, "last_seq": last_seq})
        for row in backlog:
            await websocket.send_json(change_message(row))
            last_seq = row.seq
        if backlog:
            logger.info("Cambios atrasados enviados", extra={"event": "ws_backlog", "backlog": len(backlog)})

        async def sender() -> None:
            nonlocal last_seq
            while True:
                message = await connection.queue.get()
                if message["seq"] <= last_seq:
                    continue  # ya enviado en el atrasado
                await websocket.send_json(message)
                last_seq = message["seq"]

        async def receiver() -> None:
            while True:
                text = await websocket.receive_text()
                if text == "ping":
                    await websocket.send_text("pong")

        tasks = [
            asyncio.create_task(sender()),
            asyncio.create_task(receiver()),
            asyncio.create_task(connection.closed.wait()),
        ]
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect):
                await task
        for task in done:
            with contextlib.suppress(WebSocketDisconnect):
                task.result()

        if connection.overflowed:
            # Cliente demasiado lento: se cierra y recupera por seq al reconectar.
            await websocket.close(code=TRY_AGAIN_LATER)
    except WebSocketDisconnect:
        pass
    finally:
        manager.unregister(connection)
        logger.info(
            "Cliente de tiempo real desconectado",
            extra={"event": "ws_disconnected", "connections": manager.count},
        )
