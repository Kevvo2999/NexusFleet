"""Construcción del sobre del evento y escritura en la bandeja de salida."""

import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_request_id
from app.events.clock import INSTANCE_ID, clock
from app.events.ids import correlation_id, new_id
from app.models.outbox import OutboxEvent

SCHEMA_VERSION = 1


def _jsonable(data: dict[str, Any]) -> dict[str, Any]:
    """Convierte UUID, Enum y fechas a tipos JSON."""

    def default(value: Any) -> Any:
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if hasattr(value, "value"):
            return value.value
        raise TypeError(f"Tipo no serializable: {type(value).__name__}")

    return json.loads(json.dumps(data, default=default))


def build_envelope(
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID | str,
    aggregate_version: int,
    organization_id: UUID | str,
    data: dict[str, Any],
    correlation: str | None = None,
) -> dict[str, Any]:
    """Sobre tipo CloudEvents con las extensiones del documento de diseño."""
    return {
        "specversion": "1.0",
        "id": new_id("evt"),
        "type": event_type,
        "source": get_settings().service_name,
        "subject": f"{aggregate_type}/{aggregate_id}",
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "schemaversion": SCHEMA_VERSION,
        "org": str(organization_id),
        "entityversion": aggregate_version,
        "lc": clock.tick(),
        "ins": INSTANCE_ID,
        "cor": correlation or correlation_id(get_request_id()),
        "data": _jsonable(data),
    }


def add_event(
    db: AsyncSession,
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID | str,
    aggregate_version: int,
    organization_id: UUID | str,
    data: dict[str, Any],
) -> OutboxEvent:
    """Añade el evento a la sesión: se confirma con el mismo COMMIT del negocio."""
    envelope = build_envelope(
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        aggregate_version=aggregate_version,
        organization_id=organization_id,
        data=data,
    )
    event = OutboxEvent(
        id=envelope["id"],
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        aggregate_version=aggregate_version,
        organization_id=str(organization_id),
        lamport=envelope["lc"],
        payload=envelope,
    )
    db.add(event)
    return event


async def restore_clock(db: AsyncSession) -> None:
    """Retoma el reloj lógico desde el último sello guardado."""
    result = await db.execute(select(func.max(OutboxEvent.lamport)))
    clock.restore(result.scalar_one_or_none())
