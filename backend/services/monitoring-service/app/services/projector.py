"""Aplicación de eventos de dominio a las proyecciones de lectura.

Cada evento se procesa en UNA transacción local que:
1. Registra su ``evt-`` en la bandeja de entrada; si ya estaba, se descarta
   (entrega "al menos una vez" + procesamiento idempotente = efecto único).
2. Actualiza la proyección solo si la versión del evento es posterior a la
   guardada: un evento tardío o repetido nunca hace retroceder un estado.
3. Añade una fila en ``state_changes`` por cada organización que debe verlo.
"""

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.events.clock import clock
from app.events.ids import normalize_ids
from app.models import (
    IncidentProjection,
    OrderProjection,
    ProcessedEvent,
    StateChange,
    VehicleProjection,
)

logger = logging.getLogger("app.projector")


def _audience(event_type: str, data: dict[str, Any]) -> list[str]:
    """Organizaciones que deben ver el cambio (aislamiento multiinquilino)."""
    if event_type.startswith("orden."):
        orgs = [data.get("requester_org_id"), data.get("provider_org_id")]
    elif event_type.startswith("vehiculo."):
        orgs = [data.get("organization_id")]
    elif event_type.startswith("incidente."):
        orgs = [data.get(key) for key in ("owner_org_id", "provider_org_id", "workshop_org_id")]
    else:
        orgs = []
    return sorted({str(org) for org in orgs if org})


def _apply_order(existing: OrderProjection | None, envelope: dict, data: dict) -> OrderProjection:
    projection = existing or OrderProjection(order_id=str(data["order_id"]))
    projection.vehicle_id = str(data["vehicle_id"])
    projection.requester_org_id = str(data["requester_org_id"])
    projection.provider_org_id = str(data["provider_org_id"])
    projection.type = data["type"]
    projection.status = data.get("to_status") or data["status"]
    projection.version = int(envelope["entityversion"])
    projection.last_event_id = envelope["id"]
    projection.updated_at = datetime.now(timezone.utc)
    return projection


def _apply_vehicle(existing: VehicleProjection | None, envelope: dict, data: dict) -> VehicleProjection:
    projection = existing or VehicleProjection(vehicle_id=str(data["vehicle_id"]))
    projection.organization_id = str(data["organization_id"])
    projection.plate = data["plate"]
    projection.brand = data["brand"]
    projection.model = data["model"]
    projection.branch_id = data.get("branch_id")
    projection.status = data.get("to_status") or data["status"]
    projection.version = int(envelope["entityversion"])
    projection.last_event_id = envelope["id"]
    projection.updated_at = datetime.now(timezone.utc)
    return projection


def _apply_incident(
    existing: IncidentProjection | None, envelope: dict, data: dict
) -> IncidentProjection:
    projection = existing or IncidentProjection(incident_id=str(data["incident_id"]))
    projection.vehicle_id = str(data["vehicle_id"])
    projection.plate = data["plate"]
    projection.order_id = data.get("order_id")
    projection.owner_org_id = str(data["owner_org_id"])
    projection.provider_org_id = data.get("provider_org_id")
    projection.workshop_org_id = data.get("workshop_org_id")
    projection.type = data["type"]
    projection.severity = data["severity"]
    projection.title = data["title"]
    projection.status = data["status"]
    projection.version = int(envelope["entityversion"])
    projection.last_event_id = envelope["id"]
    projection.updated_at = datetime.now(timezone.utc)
    return projection


def change_message(change: StateChange) -> dict[str, Any]:
    """Mensaje que se envía a los clientes WebSocket."""
    return {
        "type": "change",
        "seq": change.seq,
        "org": change.organization_id,
        "event": change.payload,
    }


async def apply_event(session: AsyncSession, envelope: dict[str, Any]) -> list[StateChange]:
    event_id = envelope["id"]
    event_type = envelope["type"]
    data = normalize_ids(envelope.get("data") or {})

    if await session.get(ProcessedEvent, event_id) is not None:
        logger.info(
            "Evento duplicado descartado",
            extra={"event": "event_duplicate", "event_id": event_id, "event_type": event_type},
        )
        return []
    session.add(ProcessedEvent(event_id=event_id, event_type=event_type))

    version = int(envelope.get("entityversion") or 0)
    if event_type.startswith("orden."):
        entity_type, entity_id = "orden", str(data.get("order_id"))
        existing = await session.get(OrderProjection, entity_id)
        apply = _apply_order
    elif event_type.startswith("vehiculo."):
        entity_type, entity_id = "vehiculo", str(data.get("vehicle_id"))
        existing = await session.get(VehicleProjection, entity_id)
        apply = _apply_vehicle
    elif event_type.startswith("incidente."):
        entity_type, entity_id = "incidente", str(data.get("incident_id"))
        existing = await session.get(IncidentProjection, entity_id)
        apply = _apply_incident
    else:
        return []  # tipo desconocido: solo queda registrado en el inbox

    if existing is not None and version <= existing.version:
        logger.info(
            "Evento con versión antigua ignorado",
            extra={"event": "event_stale", "event_id": event_id, "event_type": event_type},
        )
        return []

    session.add(apply(existing, envelope, data))

    summary = {
        "id": event_id,
        "type": event_type,
        "entity": entity_type,
        "entity_id": entity_id,
        "version": version,
        "lc": envelope.get("lc"),
        "time": envelope.get("time"),
        "source": envelope.get("source"),
        "cor": envelope.get("cor"),
        "data": data,
    }
    changes = [
        StateChange(
            organization_id=org,
            event_id=event_id,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_version=version,
            payload=summary,
        )
        for org in _audience(event_type, data)
    ]
    session.add_all(changes)
    await session.flush()  # asigna los seq
    return changes


async def process_event(
    session_factory: async_sessionmaker[AsyncSession], envelope: dict[str, Any]
) -> list[dict[str, Any]]:
    """Procesa un evento y devuelve los mensajes a difundir (vacío si se descartó)."""
    if "lc" in envelope:
        clock.observe(int(envelope["lc"]))  # regla de recepción de Lamport

    async with session_factory() as session:
        try:
            changes = await apply_event(session, envelope)
            messages = [change_message(change) for change in changes]
            await session.commit()
        except IntegrityError:
            # Otra réplica procesó el mismo evt- a la vez: es un duplicado.
            await session.rollback()
            return []
    return messages
