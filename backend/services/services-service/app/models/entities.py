"""Modelos de solicitudes de servicio e historial de estados."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import ServiceStatus, ServiceType

# Estados que impiden que un vehículo tenga otra solicitud activa a la vez.
ACTIVE_STATUS_SQL = "status IN ('PENDING', 'ACCEPTED', 'IN_PROGRESS')"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ServiceRequest(Base):
    __tablename__ = "service_requests"
    __table_args__ = (
        # Índice único parcial: protege ante solicitudes concurrentes.
        Index(
            "uq_service_requests_active_vehicle",
            "vehicle_id",
            unique=True,
            postgresql_where=text(ACTIVE_STATUS_SQL),
            sqlite_where=text(ACTIVE_STATUS_SQL),
        ),
        Index("ix_service_requests_requester_org_id", "requester_org_id"),
        Index("ix_service_requests_provider_org_id", "provider_org_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    requester_org_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False
    )
    provider_org_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False
    )
    type: Mapped[ServiceType] = mapped_column(
        Enum(ServiceType, name="service_type", native_enum=False),
        nullable=False,
    )
    status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, name="service_status", native_enum=False),
        nullable=False,
        default=ServiceStatus.PENDING,
        server_default=ServiceStatus.PENDING.value,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Número de versión de la entidad: crece con cada cambio y ordena los
    # eventos de una misma orden sin depender de relojes (Sección 4.1).
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    history: Mapped[list["ServiceStatusHistory"]] = relationship(
        back_populates="service_request",
        cascade="all, delete-orphan",
    )


class ServiceStatusHistory(Base):
    __tablename__ = "service_status_history"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    service_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, name="service_status", native_enum=False),
        nullable=False,
    )
    to_status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, name="service_status", native_enum=False),
        nullable=False,
    )
    changed_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    service_request: Mapped[ServiceRequest] = relationship(back_populates="history")
