"""Consultas REST de Monitoreo (expuestas por el gateway en /v1/monitoreo)."""

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.core.deps import CurrentIdentity, DbSession
from app.models import (
    IncidentProjection,
    OrderProjection,
    StateChange,
    VehicleProjection,
)
from app.services.projector import change_message

router = APIRouter(prefix="/monitoreo", tags=["monitoring"])


@router.get("/resumen", summary="Estado actual de órdenes, vehículos e incidentes de la organización")
async def snapshot(identity: CurrentIdentity, db: DbSession) -> dict:
    org = identity.organization_id
    orders = (
        await db.execute(
            select(OrderProjection)
            .where(or_(OrderProjection.requester_org_id == org, OrderProjection.provider_org_id == org))
            .order_by(OrderProjection.updated_at.desc())
        )
    ).scalars().all()
    vehicles = (
        await db.execute(
            select(VehicleProjection)
            .where(VehicleProjection.organization_id == org)
            .order_by(VehicleProjection.plate)
        )
    ).scalars().all()
    incidents = (
        await db.execute(
            select(IncidentProjection)
            .where(
                or_(
                    IncidentProjection.owner_org_id == org,
                    IncidentProjection.provider_org_id == org,
                    IncidentProjection.workshop_org_id == org,
                )
            )
            .order_by(IncidentProjection.updated_at.desc())
        )
    ).scalars().all()
    last_seq = (
        await db.execute(select(func.max(StateChange.seq)).where(StateChange.organization_id == org))
    ).scalar_one_or_none() or 0

    return {
        "organization_id": org,
        "last_seq": last_seq,
        "orders": [
            {
                "order_id": o.order_id,
                "vehicle_id": o.vehicle_id,
                "requester_org_id": o.requester_org_id,
                "provider_org_id": o.provider_org_id,
                "type": o.type,
                "status": o.status,
                "version": o.version,
                "role": "requester" if o.requester_org_id == org else "provider",
                "updated_at": o.updated_at.isoformat(),
            }
            for o in orders
        ],
        "vehicles": [
            {
                "vehicle_id": v.vehicle_id,
                "plate": v.plate,
                "brand": v.brand,
                "model": v.model,
                "branch_id": v.branch_id,
                "status": v.status,
                "version": v.version,
                "updated_at": v.updated_at.isoformat(),
            }
            for v in vehicles
        ],
        "incidents": [
            {
                "incident_id": i.incident_id,
                "vehicle_id": i.vehicle_id,
                "plate": i.plate,
                "order_id": i.order_id,
                "type": i.type,
                "severity": i.severity,
                "title": i.title,
                "status": i.status,
                "version": i.version,
                "updated_at": i.updated_at.isoformat(),
            }
            for i in incidents
        ],
    }


@router.get("/cambios", summary="Cambios posteriores a un cursor (seq)")
async def changes(
    identity: CurrentIdentity,
    db: DbSession,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    rows = (
        await db.execute(
            select(StateChange)
            .where(StateChange.organization_id == identity.organization_id, StateChange.seq > since)
            .order_by(StateChange.seq)
            .limit(limit)
        )
    ).scalars().all()
    return {"changes": [change_message(row) for row in rows]}
