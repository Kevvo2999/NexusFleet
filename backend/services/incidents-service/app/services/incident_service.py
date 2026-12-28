"""Reglas de negocio de los incidentes."""

import hashlib
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients import (
    OrdersInternalClient,
    UpstreamError,
    UpstreamNotFound,
    UsersInternalClient,
    VehiclesInternalClient,
)
from app.core.deps import Identity
from app.events.ids import new_id
from app.events.outbox import add_event
from app.models import Diagnosis, Incident, IncidentHistory, IncidentStatus, UserRole
from app.schemas.incidents import IncidentCreateRequest, IncidentTransitionRequest

S = IncidentStatus
ALLOWED_TRANSITIONS: dict[IncidentStatus, frozenset[IncidentStatus]] = {
    S.REPORTED: frozenset({S.IN_REVIEW, S.DISMISSED}),
    S.IN_REVIEW: frozenset({S.RESOLVED, S.DISMISSED}),
    S.RESOLVED: frozenset({S.CLOSED, S.IN_REVIEW}),  # IN_REVIEW: se reabre
    S.CLOSED: frozenset(),
    S.DISMISSED: frozenset(),
}
FINAL_STATUSES = frozenset({S.CLOSED, S.DISMISSED})


def event_data(incident: Incident) -> dict:
    return {
        "incident_id": incident.id,
        "vehicle_id": incident.vehicle_id,
        "plate": incident.plate,
        "order_id": incident.order_id,
        "owner_org_id": incident.owner_org_id,
        "provider_org_id": incident.provider_org_id,
        "workshop_org_id": incident.workshop_org_id,
        "reported_by_org_id": incident.reported_by_org_id,
        "type": incident.type,
        "severity": incident.severity,
        "status": incident.status,
        "title": incident.title,
    }


def add_incident_event(db: AsyncSession, incident: Incident, event_type: str, **extra) -> None:
    """Se confirma en el mismo COMMIT que el cambio (patrón outbox)."""
    add_event(
        db,
        event_type=event_type,
        aggregate_type="incidente",
        aggregate_id=incident.id,
        aggregate_version=incident.version,
        organization_id=incident.owner_org_id,
        data={**event_data(incident), **extra},
    )


def _participates(identity: Identity):
    org = identity.organization_id
    return or_(
        Incident.owner_org_id == org,
        Incident.provider_org_id == org,
        Incident.workshop_org_id == org,
    )


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} no encontrado.")


def _unavailable(exc: UpstreamError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"{exc.service} no está disponible. Intenta de nuevo.",
        headers={"Retry-After": "5"},
    )


async def get_incident(
    db: AsyncSession, identity: Identity, incident_id: str, *, for_update: bool = False
) -> Incident:
    statement = select(Incident).where(
        Incident.id == incident_id,
        _participates(identity),
    )
    if for_update:
        # populate_existing: tras esperar el bloqueo se lee la versión más reciente.
        statement = statement.with_for_update().execution_options(populate_existing=True)
    incident = await db.scalar(statement)
    if incident is None:
        # 404 también para incidentes ajenos: no se revela que existen.
        raise _not_found("Incidente")
    return incident


async def list_incidents(
    db: AsyncSession, identity: Identity, *, before: str | None, limit: int, **filters
) -> tuple[list[Incident], str | None]:
    statement = select(Incident).where(_participates(identity))
    for column, value in filters.items():
        if value is not None:
            statement = statement.where(getattr(Incident, column) == value)
    if before:
        statement = statement.where(Incident.id < before)  # inc- es UUID v7: ordena por tiempo
    rows = list(await db.scalars(statement.order_by(Incident.id.desc()).limit(limit + 1)))
    return rows[:limit], rows[limit - 1].id if len(rows) > limit else None


def _key_reused() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Esa Idempotency-Key ya se usó con otros datos.",
    )


async def _find_previous(
    db: AsyncSession, identity: Identity, key: str, request_hash: str
) -> Incident | None:
    """Respuesta guardada de un intento anterior con la misma Idempotency-Key."""
    incident = await db.scalar(
        select(Incident).where(
            Incident.reported_by_org_id == identity.organization_id,
            Incident.idempotency_key == key,
        )
    )
    if incident is not None and incident.request_hash != request_hash:
        raise _key_reused()
    return incident


async def create_incident(
    db: AsyncSession,
    identity: Identity,
    payload: IncidentCreateRequest,
    vehicles: VehiclesInternalClient,
    orders: OrdersInternalClient,
    request_id: str,
    idempotency_key: str | None,
) -> Incident:
    request_hash = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
    if idempotency_key:
        previous = await _find_previous(db, identity, idempotency_key, request_hash)
        if previous is not None:
            return previous

    org = str(identity.organization_id)
    try:
        vehicle = await vehicles.get(payload.vehicle_id, request_id)
        order = await orders.get(payload.order_id, request_id) if payload.order_id else None
    except UpstreamNotFound as exc:
        raise _not_found("Vehículo u orden") from exc
    except UpstreamError as exc:
        raise _unavailable(exc) from exc

    owner = str(vehicle["organization_id"])
    if order is not None:
        parties = {str(order["requester_org_id"]), str(order["provider_org_id"])}
        if (
            str(order["vehicle_id"]) != str(payload.vehicle_id)
            or str(order["requester_org_id"]) != owner
            or org not in parties
        ):
            raise _not_found("Vehículo u orden")
    elif org != owner:
        # Un lavadero o taller solo reporta sobre un vehículo que atiende.
        raise _not_found("Vehículo u orden")

    incident = Incident(
        id=new_id("inc"),
        vehicle_id=payload.vehicle_id,
        plate=vehicle["plate"],
        order_id=payload.order_id,
        owner_org_id=UUID(owner),
        provider_org_id=UUID(order["provider_org_id"]) if order else None,
        reported_by_org_id=identity.organization_id,
        reported_by=identity.user_id,
        type=payload.type,
        severity=payload.severity,
        status=S.REPORTED,
        title=payload.title,
        description=payload.description,
        version=1,
        idempotency_key=idempotency_key,
        request_hash=request_hash if idempotency_key else None,
    )
    db.add(incident)
    add_incident_event(db, incident, "incidente.reportado", created_by=identity.user_id)
    try:
        await db.commit()
    except IntegrityError:
        # Dos envíos simultáneos con la misma clave: gana el primero.
        await db.rollback()
        previous = (
            await _find_previous(db, identity, idempotency_key, request_hash)
            if idempotency_key
            else None
        )
        if previous is None:
            raise
        return previous
    return incident


def _check_permission(identity: Identity, incident: Incident, target: IncidentStatus) -> None:
    """Atenderlo lo puede hacer cualquier participante; cerrarlo, solo la dueña."""
    roles = {UserRole.ADMIN, UserRole.SUPERVISOR}
    reopening = incident.status == S.RESOLVED and target == S.IN_REVIEW
    if target in FINAL_STATUSES or reopening:
        allowed = identity.organization_id == incident.owner_org_id
    else:
        allowed = True
        roles.add(UserRole.TECHNICIAN)
    if not allowed or identity.role not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para este cambio de estado.",
        )


async def transition_incident(
    db: AsyncSession, identity: Identity, incident_id: str, payload: IncidentTransitionRequest
) -> Incident:
    incident = await get_incident(db, identity, incident_id, for_update=True)
    target = payload.to_status
    if target == incident.status:
        return incident  # reintento de un cambio ya aplicado: mismo resultado, sin otro evento
    if target not in ALLOWED_TRANSITIONS[incident.status]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"No se puede pasar a {target.value}: el estado actual es {incident.status.value}.",
        )
    _check_permission(identity, incident, target)

    previous = incident.status
    incident.status = target
    _touch(incident)
    db.add(
        IncidentHistory(
            incident_id=incident.id,
            version=incident.version,
            from_status=previous,
            to_status=target,
            changed_by=identity.user_id,
            changed_by_org_id=identity.organization_id,
            comment=payload.comment,
        )
    )
    add_incident_event(
        db,
        incident,
        "incidente.estado-cambiado",
        from_status=previous,
        to_status=target,
        changed_by=identity.user_id,
        changed_by_org_id=identity.organization_id,
        comment=payload.comment,
    )
    await db.commit()
    return incident


def _touch(incident: Incident) -> None:
    incident.version += 1
    incident.updated_at = datetime.now(timezone.utc)


def _require_open(incident: Incident) -> None:
    if incident.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El incidente ya terminó (estado {incident.status.value}).",
        )


async def assign_workshop(
    db: AsyncSession,
    identity: Identity,
    incident_id: str,
    workshop: UUID,
    users: UsersInternalClient,
    request_id: str,
) -> Incident:
    """La dueña deriva el incidente a un taller vinculado, que pasa a participar."""
    incident = await get_incident(db, identity, incident_id)
    if identity.organization_id != incident.owner_org_id or identity.role not in {
        UserRole.ADMIN,
        UserRole.SUPERVISOR,
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un administrador o supervisor de la empresa dueña puede derivarlo.",
        )
    try:
        linked = await users.is_linked(identity.organization_id, workshop, request_id)
    except UpstreamError as exc:
        raise _unavailable(exc) from exc
    if not linked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No existe un vínculo activo con ese taller.",
        )

    incident = await get_incident(db, identity, incident_id, for_update=True)
    if incident.workshop_org_id == workshop:
        return incident
    _require_open(incident)
    incident.workshop_org_id = workshop
    _touch(incident)
    add_incident_event(db, incident, "incidente.derivado", changed_by=identity.user_id)
    await db.commit()
    return incident


async def add_diagnosis(
    db: AsyncSession, identity: Identity, incident_id: str, text: str, idempotency_key: str | None
) -> Diagnosis:
    if identity.role == UserRole.OPERATOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un operador no puede registrar diagnósticos.",
        )
    # Con la fila bloqueada, dos reintentos simultáneos se procesan uno tras otro.
    incident = await get_incident(db, identity, incident_id, for_update=True)
    if idempotency_key:
        previous = await db.scalar(
            select(Diagnosis).where(
                Diagnosis.incident_id == incident_id,
                Diagnosis.idempotency_key == idempotency_key,
            )
        )
        if previous is not None:
            if previous.text != text or previous.author_org_id != identity.organization_id:
                raise _key_reused()
            return previous
    _require_open(incident)
    _touch(incident)
    diagnosis = Diagnosis(
        incident_id=incident.id,
        version=incident.version,
        text=text,
        author=identity.user_id,
        author_org_id=identity.organization_id,
        idempotency_key=idempotency_key,
    )
    db.add(diagnosis)
    add_incident_event(
        db,
        incident,
        "incidente.diagnostico-agregado",
        diagnosis=text,
        changed_by=identity.user_id,
        changed_by_org_id=identity.organization_id,
    )
    await db.commit()
    return diagnosis


async def list_diagnoses(
    db: AsyncSession, identity: Identity, incident_id: str
) -> list[Diagnosis]:
    await get_incident(db, identity, incident_id)
    return list(
        await db.scalars(
            select(Diagnosis)
            .where(Diagnosis.incident_id == incident_id)
            .order_by(Diagnosis.version)
        )
    )


async def list_history(
    db: AsyncSession, identity: Identity, incident_id: str
) -> list[IncidentHistory]:
    await get_incident(db, identity, incident_id)
    return list(
        await db.scalars(
            select(IncidentHistory)
            .where(IncidentHistory.incident_id == incident_id)
            .order_by(IncidentHistory.version)
        )
    )
