"""Conexiones WebSocket activas agrupadas por organización."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("app.realtime")


@dataclass(eq=False)
class Connection:
    organization_id: str
    queue: asyncio.Queue
    overflowed: bool = False
    closed: asyncio.Event = field(default_factory=asyncio.Event)


class ConnectionManager:
    def __init__(self, queue_size: int = 256) -> None:
        self._queue_size = queue_size
        self._by_org: dict[str, set[Connection]] = {}

    @property
    def count(self) -> int:
        return sum(len(conns) for conns in self._by_org.values())

    def register(self, organization_id: str) -> Connection:
        connection = Connection(organization_id, asyncio.Queue(maxsize=self._queue_size))
        self._by_org.setdefault(organization_id, set()).add(connection)
        return connection

    def unregister(self, connection: Connection) -> None:
        conns = self._by_org.get(connection.organization_id)
        if conns is not None:
            conns.discard(connection)
            if not conns:
                del self._by_org[connection.organization_id]

    def dispatch(self, message: dict[str, Any]) -> int:
        """Entrega el mensaje a las conexiones de su organización.

        Contrapresión: el búfer por conexión está acotado. Si un cliente lento lo
        llena, se marca y se cierra; al reconectar recupera lo perdido por seq.
        """
        delivered = 0
        for connection in list(self._by_org.get(message.get("org", ""), ())):
            try:
                connection.queue.put_nowait(message)
                delivered += 1
            except asyncio.QueueFull:
                connection.overflowed = True
                connection.closed.set()
        return delivered
