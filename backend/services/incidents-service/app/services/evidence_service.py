"""Evidencias: anunciar el archivo, subirlo directo a MinIO y confirmarlo."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import Identity
from app.events.ids import new_id
from app.models import Evidence, EvidenceStatus, Incident
from app.schemas.incidents import EvidenceCreateRequest
from app.services.incident_service import FINAL_STATUSES, add_incident_event, get_incident
from app.storage import EvidenceStorage, StorageUnavailable

EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/heic": "heic",
    "video/mp4": "mp4",
    "video/quicktime": "mov",  # videos del iPhone
}


def _object_key(incident: Incident, payload: EvidenceCreateRequest) -> str:
    extension = EXTENSIONS[payload.content_type]
    return f"{incident.owner_org_id}/blobs/{payload.sha256}.{extension}"


def _mark_ready(
    db: AsyncSession, incident: Incident, evidence: Evidence, identity: Identity
) -> None:
    evidence.status = EvidenceStatus.READY
    incident.version += 1
    incident.updated_at = datetime.now(timezone.utc)
    add_incident_event(
        db,
        incident,
        "incidente.evidencia-agregada",
        evidence_id=evidence.id,
        content_type=evidence.content_type,
        changed_by=identity.user_id,
    )


async def _open_incident(db: AsyncSession, identity: Identity, incident_id: str) -> Incident:
    """Bloquea la fila: dos evidencias a la vez no repiten número de versión."""
    incident = await get_incident(db, identity, incident_id, for_update=True)
    if incident.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El incidente está cerrado y no admite más evidencias.",
        )
    return incident


async def request_upload(
    db: AsyncSession,
    identity: Identity,
    incident_id: str,
    payload: EvidenceCreateRequest,
    storage: EvidenceStorage,
) -> tuple[Evidence, dict | None]:
    """Devuelve la evidencia y, si falta el archivo, cómo subirlo."""
    limit = get_settings().evidence_max_bytes
    if payload.size_bytes > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"El archivo supera el máximo de {limit // (1024 * 1024)} MB.",
        )
    incident = await _open_incident(db, identity, incident_id)

    evidence = await db.scalar(
        select(Evidence).where(
            Evidence.incident_id == incident.id, Evidence.sha256 == payload.sha256
        )
    )
    if evidence is None:
        # Se deduplica dentro de cada empresa, nunca entre empresas distintas.
        stored = await db.scalar(
            select(Evidence)
            .join(Incident)
            .where(
                Incident.owner_org_id == incident.owner_org_id,
                Evidence.sha256 == payload.sha256,
                Evidence.status == EvidenceStatus.READY,
            )
            .limit(1)
        )
        evidence = Evidence(
            id=new_id("evd"),
            incident_id=incident.id,
            sha256=payload.sha256,
            object_key=stored.object_key if stored else _object_key(incident, payload),
            filename=payload.filename,
            # Si ya existe, el tipo y el tamaño son los del archivo guardado.
            content_type=stored.content_type if stored else payload.content_type,
            size_bytes=stored.size_bytes if stored else payload.size_bytes,
            status=EvidenceStatus.PENDING,
            uploaded_by=identity.user_id,
        )
        db.add(evidence)
        if stored is not None:
            _mark_ready(db, incident, evidence, identity)
    elif evidence.status == EvidenceStatus.PENDING:
        # Reintento con los datos corregidos.
        evidence.object_key = _object_key(incident, payload)
        evidence.content_type = payload.content_type
        evidence.size_bytes = payload.size_bytes
    await db.commit()

    if evidence.status == EvidenceStatus.READY:
        return evidence, None
    return evidence, storage.upload_request(
        evidence.object_key,
        sha256=evidence.sha256,
        size=evidence.size_bytes,
        content_type=evidence.content_type,
    )


async def confirm_upload(
    db: AsyncSession,
    identity: Identity,
    incident_id: str,
    evidence_id: str,
    storage: EvidenceStorage,
) -> Evidence:
    evidence = await get_evidence(db, identity, incident_id, evidence_id)
    if evidence.status == EvidenceStatus.READY:
        return evidence
    try:
        # Sin bloquear la fila del incidente mientras se consulta a MinIO.
        stored = await storage.is_stored(
            evidence.object_key, sha256=evidence.sha256, size=evidence.size_bytes
        )
    except StorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El almacenamiento de evidencias no está disponible.",
        ) from exc
    if not stored:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El archivo todavía no se ha subido o no coincide con el anunciado.",
        )

    incident = await _open_incident(db, identity, incident_id)
    await db.refresh(evidence)
    if evidence.status != EvidenceStatus.READY:  # otra confirmación pudo adelantarse
        _mark_ready(db, incident, evidence, identity)
    await db.commit()
    return evidence


async def get_evidence(
    db: AsyncSession, identity: Identity, incident_id: str, evidence_id: str
) -> Evidence:
    await get_incident(db, identity, incident_id)
    evidence = await db.get(Evidence, evidence_id)
    if evidence is None or evidence.incident_id != incident_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia no encontrada."
        )
    return evidence


async def list_evidences(
    db: AsyncSession, identity: Identity, incident_id: str
) -> list[Evidence]:
    await get_incident(db, identity, incident_id)
    return list(
        await db.scalars(
            select(Evidence).where(Evidence.incident_id == incident_id).order_by(Evidence.id)
        )
    )
