"""Evidencias de un incidente: anunciar, subir a MinIO y confirmar."""

from fastapi import APIRouter

from app.core.deps import CurrentIdentity, DbSession, StorageDep
from app.models import Evidence, EvidenceStatus
from app.schemas.incidents import (
    EvidenceCreateRequest,
    EvidenceRead,
    EvidenceUploadResponse,
)
from app.services import evidence_service
from app.storage import EvidenceStorage

router = APIRouter(prefix="/incidentes/{incident_id}/evidencias", tags=["evidences"])


def _read(evidence: Evidence, storage: EvidenceStorage) -> EvidenceRead:
    result = EvidenceRead.model_validate(evidence)
    if evidence.status == EvidenceStatus.READY:
        result.download_url = storage.download_url(evidence.object_key)
    return result


@router.post("", response_model=EvidenceUploadResponse, summary="1. Anunciar el archivo")
async def request_upload(
    incident_id: str,
    payload: EvidenceCreateRequest,
    db: DbSession,
    identity: CurrentIdentity,
    storage: StorageDep,
):
    """Devuelve la URL prefirmada para el PUT, o nada si el archivo ya estaba guardado."""
    evidence, upload = await evidence_service.request_upload(
        db, identity, incident_id, payload, storage
    )
    return {"evidence": _read(evidence, storage), "upload": upload}


@router.post(
    "/{evidence_id}/confirmacion",
    response_model=EvidenceRead,
    summary="2. Confirmar después de subirlo",
)
async def confirm_upload(
    incident_id: str,
    evidence_id: str,
    db: DbSession,
    identity: CurrentIdentity,
    storage: StorageDep,
):
    evidence = await evidence_service.confirm_upload(
        db, identity, incident_id, evidence_id, storage
    )
    return _read(evidence, storage)


@router.get("", response_model=list[EvidenceRead])
async def list_evidences(
    incident_id: str, db: DbSession, identity: CurrentIdentity, storage: StorageDep
):
    return [
        _read(e, storage)
        for e in await evidence_service.list_evidences(db, identity, incident_id)
    ]


@router.get("/{evidence_id}", response_model=EvidenceRead)
async def get_evidence(
    incident_id: str,
    evidence_id: str,
    db: DbSession,
    identity: CurrentIdentity,
    storage: StorageDep,
):
    evidence = await evidence_service.get_evidence(db, identity, incident_id, evidence_id)
    return _read(evidence, storage)
