"""Incidentes (el gateway los expone en /api/incidents)."""

from typing import Annotated

from fastapi import APIRouter, Header, Query, Request, status

from app.core.deps import (
    CurrentIdentity,
    DbSession,
    OrdersClientDep,
    UsersClientDep,
    VehiclesClientDep,
)
from app.models import IncidentSeverity, IncidentStatus
from app.schemas.ids import OrderId, VehicleId
from app.schemas.incidents import (
    DiagnosisCreateRequest,
    DiagnosisRead,
    IncidentAssignRequest,
    IncidentCreateRequest,
    IncidentHistoryRead,
    IncidentPage,
    IncidentRead,
    IncidentTransitionRequest,
)
from app.services import incident_service

router = APIRouter(prefix="/incidentes", tags=["incidents"])

IdempotencyKey = Annotated[str | None, Header(min_length=8, max_length=100)]


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreateRequest,
    request: Request,
    db: DbSession,
    identity: CurrentIdentity,
    vehicles: VehiclesClientDep,
    orders: OrdersClientDep,
    idempotency_key: IdempotencyKey = None,
):
    """Reporta un incidente. Con ``Idempotency-Key``, reintentar no lo duplica."""
    return await incident_service.create_incident(
        db,
        identity,
        payload,
        vehicles,
        orders,
        getattr(request.state, "request_id", "-"),
        idempotency_key,
    )


@router.get("", response_model=IncidentPage, summary="Del más reciente al más antiguo")
async def list_incidents(
    db: DbSession,
    identity: CurrentIdentity,
    incident_status: Annotated[IncidentStatus | None, Query(alias="status")] = None,
    severity: IncidentSeverity | None = None,
    vehicle_id: VehicleId | None = None,
    order_id: OrderId | None = None,
    before: Annotated[str | None, Query(max_length=48)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    incidents, next_before = await incident_service.list_incidents(
        db,
        identity,
        before=before,
        limit=limit,
        status=incident_status,
        severity=severity,
        vehicle_id=vehicle_id,
        order_id=order_id,
    )
    return {"incidents": incidents, "next_before": next_before}


@router.get("/{incident_id}", response_model=IncidentRead)
async def get_incident(incident_id: str, db: DbSession, identity: CurrentIdentity):
    return await incident_service.get_incident(db, identity, incident_id)


@router.post("/{incident_id}/transicion", response_model=IncidentRead)
async def transition_incident(
    incident_id: str, payload: IncidentTransitionRequest, db: DbSession, identity: CurrentIdentity
):
    return await incident_service.transition_incident(db, identity, incident_id, payload)


@router.post("/{incident_id}/derivacion", response_model=IncidentRead, summary="Derivar a un taller")
async def assign_workshop(
    incident_id: str,
    payload: IncidentAssignRequest,
    request: Request,
    db: DbSession,
    identity: CurrentIdentity,
    users: UsersClientDep,
):
    return await incident_service.assign_workshop(
        db,
        identity,
        incident_id,
        payload.workshop_org_id,
        users,
        getattr(request.state, "request_id", "-"),
    )


@router.post(
    "/{incident_id}/diagnosticos", response_model=DiagnosisRead, status_code=status.HTTP_201_CREATED
)
async def add_diagnosis(
    incident_id: str,
    payload: DiagnosisCreateRequest,
    db: DbSession,
    identity: CurrentIdentity,
    idempotency_key: IdempotencyKey = None,
):
    return await incident_service.add_diagnosis(
        db, identity, incident_id, payload.text, idempotency_key
    )


@router.get("/{incident_id}/diagnosticos", response_model=list[DiagnosisRead])
async def list_diagnoses(incident_id: str, db: DbSession, identity: CurrentIdentity):
    return await incident_service.list_diagnoses(db, identity, incident_id)


@router.get("/{incident_id}/historial", response_model=list[IncidentHistoryRead])
async def get_history(incident_id: str, db: DbSession, identity: CurrentIdentity):
    return await incident_service.list_history(db, identity, incident_id)
