"""Trabajo realizado, entrega con firma, correcciones y reporte en Excel."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from app.core.config import get_settings
from app.core.deps import (
    CurrentIdentity,
    DbSession,
    StorageDep,
    UsersClientDep,
    require_roles,
)
from app.models import OrderCorrection, ServiceRequest, UserRole
from app.schemas.ids import OrderId, OrgId
from app.schemas.services import ServiceRequestRead
from app.schemas.work import (
    CorrectionRead,
    CorrectionRequest,
    DeliveryRequest,
    WorkRequest,
)
from app.services import report_service, work_service

router = APIRouter(tags=["work"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.put("/ordenes/{request_id}/trabajo", response_model=ServiceRequestRead)
async def register_work(
    request_id: OrderId, payload: WorkRequest, db: DbSession, identity: CurrentIdentity
) -> ServiceRequest:
    return await work_service.register_work(db, identity, request_id, payload)


@router.post("/ordenes/{request_id}/entrega", response_model=ServiceRequestRead)
async def deliver(
    request_id: OrderId,
    payload: DeliveryRequest,
    db: DbSession,
    identity: CurrentIdentity,
    storage: StorageDep,
) -> ServiceRequest:
    return await work_service.deliver(db, identity, request_id, payload, storage)


@router.get("/ordenes/{request_id}/firma", response_class=Response)
async def get_signature(
    request_id: OrderId, db: DbSession, identity: CurrentIdentity, storage: StorageDep
) -> Response:
    content = await work_service.load_signature(db, identity, request_id, storage)
    return Response(content, media_type="image/png", headers={"Cache-Control": "private"})


@router.post(
    "/ordenes/{request_id}/correcciones",
    response_model=CorrectionRead,
    status_code=status.HTTP_201_CREATED,
)
async def correct(
    request_id: OrderId,
    payload: CorrectionRequest,
    db: DbSession,
    identity: CurrentIdentity,
    idempotency_key: Annotated[str | None, Header(min_length=8, max_length=100)] = None,
) -> OrderCorrection:
    return await work_service.correct(db, identity, request_id, payload, idempotency_key)


@router.get("/ordenes/{request_id}/correcciones", response_model=list[CorrectionRead])
async def list_corrections(
    request_id: OrderId, db: DbSession, identity: CurrentIdentity
) -> list[OrderCorrection]:
    return await work_service.list_corrections(db, identity, request_id)


@router.get("/reportes/ordenes.xlsx", response_class=Response, summary="Reporte en Excel")
async def orders_report(
    request: Request,
    db: DbSession,
    users_client: UsersClientDep,
    storage: StorageDep,
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
    organization_id: Annotated[OrgId | None, Query(description="Solo con esta empresa")] = None,
    identity=Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
) -> Response:
    content = await report_service.build_report(
        db,
        identity,
        users_client,
        storage,
        get_settings(),
        start=start,
        end=end,
        counterpart=organization_id,
        request_id=getattr(request.state, "request_id", "-"),
    )
    name = f"Reporte_{start:%d-%m-%Y}_{end:%d-%m-%Y}.xlsx"
    return Response(
        content,
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
