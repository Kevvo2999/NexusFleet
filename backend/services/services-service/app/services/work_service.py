"""Trabajo realizado, entrega con firma y correcciones posteriores.

Hasta la entrega, el proveedor puede editar el trabajo. La firma lo cierra: a
partir de ahí solo un administrador o supervisor puede corregirlo, siempre con
un motivo, y cada corrección se agrega al historial sin borrar la anterior.
"""

import base64
import binascii
import hashlib
import struct
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Identity
from app.events.outbox import add_event
from app.models import OrderCorrection, ServiceRequest, ServiceStatus, UserRole
from app.schemas.work import CorrectionRequest, DeliveryRequest, WorkRequest
from app.services.service_request_service import get_request, order_data
from app.services.worker_service import get_active_worker
from app.storage import SignatureStorage, StorageUnavailable

SIGNATURE_MAX_BYTES = 300 * 1024
SIGNATURE_MAX_PIXELS = 4000
WORK_STATUSES = frozenset(
    {ServiceStatus.ACCEPTED, ServiceStatus.IN_PROGRESS, ServiceStatus.COMPLETED}
)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _require_provider(identity: Identity, request: ServiceRequest) -> None:
    if identity.organization_id != request.provider_org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo la empresa que realiza el servicio puede hacer esto.",
        )


def _touch(request: ServiceRequest) -> None:
    request.version += 1
    request.updated_at = datetime.now(timezone.utc)


def _add_event(
    db: AsyncSession, request: ServiceRequest, event_type: str, identity: Identity, **extra
) -> None:
    # Sin nombres de trabajadores ni de quien firma: los eventos se copian en
    # otros servicios, y quien los necesite puede consultar la orden.
    add_event(
        db,
        event_type=event_type,
        aggregate_type="orden",
        aggregate_id=request.id,
        aggregate_version=request.version,
        organization_id=request.requester_org_id,
        data={
            **order_data(request),
            "changed_by": identity.user_id,
            "changed_by_org_id": identity.organization_id,
            **extra,
        },
    )


async def register_work(
    db: AsyncSession, identity: Identity, request_id: UUID, payload: WorkRequest
) -> ServiceRequest:
    request = await get_request(db, identity, request_id, for_update=True)
    _require_provider(identity, request)
    if request.status not in WORK_STATUSES:
        raise _conflict(
            f"No se puede registrar el trabajo: la orden está en {request.status.value}."
        )
    if request.delivered_at is not None:
        raise _conflict("La orden ya fue entregada: usa una corrección con su motivo.")

    values = payload.model_dump()
    if all(getattr(request, field) == value for field, value in values.items()):
        return request  # reintento de un registro ya aplicado
    if payload.worker_id != request.worker_id:
        worker = await get_active_worker(db, identity, payload.worker_id)
        request.worker_name = worker.full_name
    for field, value in values.items():
        setattr(request, field, value)
    request.registered_by = identity.user_id
    _touch(request)
    _add_event(db, request, "orden.trabajo-registrado", identity)
    await db.commit()
    return request


def png_size(content: bytes) -> tuple[int, int] | None:
    """Ancho y alto de un PNG, o None si no lo es."""
    if len(content) < 45 or content[:8] != b"\x89PNG\r\n\x1a\n" or content[12:16] != b"IHDR":
        return None
    if content[-8:-4] != b"IEND":
        return None
    return struct.unpack(">II", content[16:24])


def _decode_signature(encoded: str) -> bytes:
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        content = b""
    size = png_size(content)
    if (
        size is None
        or len(content) > SIGNATURE_MAX_BYTES
        or not all(1 <= side <= SIGNATURE_MAX_PIXELS for side in size)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="La firma debe ser una imagen PNG en base64 de hasta 300 KB.",
        )
    return content


def signature_key(request: ServiceRequest) -> str:
    return f"{request.provider_org_id}/blobs/{request.signature_sha256}.png"


async def deliver(
    db: AsyncSession,
    identity: Identity,
    request_id: UUID,
    payload: DeliveryRequest,
    storage: SignatureStorage,
) -> ServiceRequest:
    signature = _decode_signature(payload.signature_png)
    sha256 = hashlib.sha256(signature).hexdigest()

    def check(request: ServiceRequest) -> bool:
        """True si esta misma entrega ya quedó registrada."""
        _require_provider(identity, request)
        if request.delivered_at is not None:
            if (request.signature_sha256, request.signer_name, request.signer_type) == (
                sha256,
                payload.signer_name,
                payload.signer_type,
            ):
                return True
            raise _conflict("El vehículo ya fue entregado.")
        if request.status != ServiceStatus.COMPLETED:
            raise _conflict(
                f"Solo se entrega una orden completada: está en {request.status.value}."
            )
        if request.worker_id is None:
            raise _conflict("Antes de entregar, registra quién hizo el trabajo.")
        return False

    request = await get_request(db, identity, request_id)
    if check(request):
        return request
    # La firma se guarda antes de bloquear la fila. Si el COMMIT fallara, queda
    # un archivo sin usar, nunca una entrega sin firma.
    try:
        await storage.save(f"{request.provider_org_id}/blobs/{sha256}.png", signature, sha256)
    except StorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo guardar la firma. La entrega no se registró: intenta de nuevo.",
            headers={"Retry-After": "5"},
        ) from exc

    request = await get_request(db, identity, request_id, for_update=True)
    if check(request):
        return request
    request.signer_name = payload.signer_name
    request.signer_type = payload.signer_type
    request.signature_sha256 = sha256
    request.delivered_at = datetime.now(timezone.utc)
    request.delivered_by = identity.user_id
    _touch(request)
    _add_event(db, request, "orden.entregada", identity, signature_sha256=sha256)
    await db.commit()
    return request


async def load_signature(
    db: AsyncSession, identity: Identity, request_id: UUID, storage: SignatureStorage
) -> bytes:
    request = await get_request(db, identity, request_id)
    if request.delivered_at is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="La orden aún no tiene firma."
        )
    try:
        return await storage.load(signature_key(request))
    except StorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La firma no está disponible. Intenta de nuevo.",
            headers={"Retry-After": "5"},
        ) from exc


async def correct(
    db: AsyncSession,
    identity: Identity,
    request_id: UUID,
    payload: CorrectionRequest,
    idempotency_key: str | None,
) -> OrderCorrection:
    request = await get_request(db, identity, request_id, for_update=True)
    _require_provider(identity, request)
    if identity.role not in {UserRole.ADMIN, UserRole.SUPERVISOR}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un administrador o supervisor puede corregir una entrega.",
        )

    fingerprint = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
    if idempotency_key:
        previous = await db.scalar(
            select(OrderCorrection).where(
                OrderCorrection.service_request_id == request.id,
                OrderCorrection.idempotency_key == idempotency_key,
            )
        )
        if previous is not None:
            if previous.request_hash != fingerprint:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Esa Idempotency-Key ya se usó con otros datos.",
                )
            return previous
    if request.delivered_at is None:
        raise _conflict("La orden no se ha entregado: edita directamente el trabajo.")

    changes: dict[str, dict] = {}
    if payload.worker_id is not None and payload.worker_id != request.worker_id:
        worker = await get_active_worker(db, identity, payload.worker_id)
        changes["worker_name"] = {"from": request.worker_name, "to": worker.full_name}
        request.worker_id = worker.id
        request.worker_name = worker.full_name
    for field in ("service", "vehicle_color", "has_baby_seat"):
        value = getattr(payload, field)
        if value is not None and value != getattr(request, field):
            changes[field] = {"from": getattr(request, field), "to": value}
            setattr(request, field, value)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="La corrección no cambia ningún dato.",
        )

    _touch(request)
    correction = OrderCorrection(
        service_request_id=request.id,
        version=request.version,
        reason=payload.reason,
        changes=changes,
        corrected_by=identity.user_id,
        idempotency_key=idempotency_key,
        request_hash=fingerprint,
    )
    db.add(correction)
    _add_event(
        db, request, "orden.corregida", identity, reason=payload.reason, fields=sorted(changes)
    )
    await db.commit()
    return correction


async def list_corrections(
    db: AsyncSession, identity: Identity, request_id: UUID
) -> list[OrderCorrection]:
    await get_request(db, identity, request_id)
    return list(
        await db.scalars(
            select(OrderCorrection)
            .where(OrderCorrection.service_request_id == request_id)
            .order_by(OrderCorrection.version)
        )
    )
