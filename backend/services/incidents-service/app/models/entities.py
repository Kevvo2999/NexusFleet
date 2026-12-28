"""Modelos de incidentes, su historial y sus evidencias."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import EvidenceStatus, IncidentSeverity, IncidentStatus, IncidentType


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(kind: type, name: str) -> Enum:
    return Enum(kind, name=name, native_enum=False, length=32)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        # Un reintento de la misma empresa con la misma clave no crea otro reporte.
        UniqueConstraint("reported_by_org_id", "idempotency_key", name="uq_incidents_idempotency"),
        Index("ix_incidents_owner", "owner_org_id", "id"),
        Index("ix_incidents_provider", "provider_org_id", "id"),
        Index("ix_incidents_workshop", "workshop_org_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # inc-…
    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    # Copia de la placa al reportar: los avisos y el monitor no dependen de Vehículos.
    plate: Mapped[str] = mapped_column(String(32), nullable=False)
    order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), index=True)
    owner_org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    # Lavadero o taller de la orden; vacío si el incidente no está ligado a una.
    provider_org_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    # Taller al que la dueña derivó el incidente.
    workshop_org_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    reported_by_org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reported_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    type: Mapped[IncidentType] = mapped_column(_enum(IncidentType, "incident_type"), nullable=False)
    severity: Mapped[IncidentSeverity] = mapped_column(
        _enum(IncidentSeverity, "incident_severity"), nullable=False
    )
    status: Mapped[IncidentStatus] = mapped_column(
        _enum(IncidentStatus, "incident_status"), nullable=False, default=IncidentStatus.REPORTED
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    # Huella del cuerpo original: detecta la misma clave con otro contenido.
    request_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class IncidentHistory(Base):
    __tablename__ = "incident_history"
    __table_args__ = (UniqueConstraint("incident_id", "version", name="uq_incident_history_version"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"), primary_key=True, autoincrement=True
    )
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    from_status: Mapped[IncidentStatus] = mapped_column(
        _enum(IncidentStatus, "incident_status"), nullable=False
    )
    to_status: Mapped[IncidentStatus] = mapped_column(
        _enum(IncidentStatus, "incident_status"), nullable=False
    )
    changed_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    changed_by_org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class Diagnosis(Base):
    """Diagnósticos y observaciones: solo se agregan, nunca se editan ni se borran."""

    __tablename__ = "diagnoses"
    __table_args__ = (
        UniqueConstraint("incident_id", "version", name="uq_diagnoses_version"),
        UniqueConstraint("incident_id", "idempotency_key", name="uq_diagnoses_idempotency"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"), primary_key=True, autoincrement=True
    )
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    author_org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class Evidence(Base):
    """Foto o video de un incidente. El archivo vive en MinIO, no en la base."""

    __tablename__ = "evidences"
    __table_args__ = (
        UniqueConstraint("incident_id", "sha256", name="uq_evidences_incident_sha256"),
        Index("ix_evidences_sha256", "sha256"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # evd-…
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # Se deriva del contenido: el mismo archivo se guarda una sola vez.
    object_key: Mapped[str] = mapped_column(String(128), nullable=False)
    filename: Mapped[str] = mapped_column(String(160), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[EvidenceStatus] = mapped_column(
        _enum(EvidenceStatus, "evidence_status"), nullable=False, default=EvidenceStatus.PENDING
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
