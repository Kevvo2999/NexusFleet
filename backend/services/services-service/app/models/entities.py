"""Modelos de solicitudes de servicio e historial de estados."""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.events.ids import new_id
from app.models.base import Base
from app.models.enums import ServiceStatus, ServiceType, SignerType
from app.models.types import EntityId

# Estados que impiden que un vehículo tenga otra solicitud activa a la vez.
ACTIVE_STATUS_SQL = "status IN ('PENDING', 'ACCEPTED', 'IN_PROGRESS')"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Worker(Base):
    """Persona que realiza los trabajos. No tiene cuenta de usuario."""

    __tablename__ = "workers"
    __table_args__ = (
        UniqueConstraint("organization_id", "name_key", name="uq_workers_org_name"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    organization_id: Mapped[str] = mapped_column(EntityId("org"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_by: Mapped[str] = mapped_column(EntityId("usr"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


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

    id: Mapped[str] = mapped_column(
        EntityId("ord"), primary_key=True, default=lambda: new_id("ord")
    )
    vehicle_id: Mapped[str] = mapped_column(
        EntityId("veh"), nullable=False, index=True
    )
    requester_org_id: Mapped[str] = mapped_column(
        EntityId("org"), nullable=False
    )
    provider_org_id: Mapped[str] = mapped_column(
        EntityId("org"), nullable=False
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
    created_by: Mapped[str] = mapped_column(EntityId("usr"), nullable=False)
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

    # Copia de los datos del vehículo al crear la orden: el proveedor no tiene
    # acceso a la flota del cliente.
    vehicle_plate: Mapped[str | None] = mapped_column(String(32))
    vehicle_model: Mapped[str | None] = mapped_column(String(160))

    # Trabajo realizado. El nombre se copia para que el historial no cambie si
    # el trabajador se renombra.
    vehicle_color: Mapped[str | None] = mapped_column(String(50))
    has_baby_seat: Mapped[bool | None] = mapped_column(Boolean)
    service: Mapped[str | None] = mapped_column(String(500))
    worker_id: Mapped[str | None] = mapped_column(
        ForeignKey("workers.id", name="fk_service_requests_worker")
    )
    worker_name: Mapped[str | None] = mapped_column(String(120))
    registered_by: Mapped[str | None] = mapped_column(EntityId("usr"))

    # Entrega con firma. COMPLETED sin ``delivered_at`` = pendiente de entrega.
    signer_name: Mapped[str | None] = mapped_column(String(120))
    signer_type: Mapped[SignerType | None] = mapped_column(
        Enum(SignerType, name="signer_type", native_enum=False, length=32)
    )
    signature_sha256: Mapped[str | None] = mapped_column(String(64))
    signature_key: Mapped[str | None] = mapped_column(String(128))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_by: Mapped[str | None] = mapped_column(EntityId("usr"))

    history: Mapped[list["ServiceStatusHistory"]] = relationship(
        back_populates="service_request",
        cascade="all, delete-orphan",
    )


class ServiceStatusHistory(Base):
    __tablename__ = "service_status_history"

    id: Mapped[str] = mapped_column(
        EntityId("hst"), primary_key=True, default=lambda: new_id("hst")
    )
    service_request_id: Mapped[str] = mapped_column(
        EntityId("ord"),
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
    changed_by: Mapped[str] = mapped_column(EntityId("usr"), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    service_request: Mapped[ServiceRequest] = relationship(back_populates="history")


class OrderCorrection(Base):
    """Corrección posterior a la entrega: solo se agregan, nunca se editan."""

    __tablename__ = "order_corrections"
    __table_args__ = (
        UniqueConstraint("service_request_id", "version", name="uq_corrections_version"),
        UniqueConstraint(
            "service_request_id", "idempotency_key", name="uq_corrections_idempotency"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"), primary_key=True, autoincrement=True
    )
    service_request_id: Mapped[str] = mapped_column(
        ForeignKey("service_requests.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    changes: Mapped[dict] = mapped_column(JSON, nullable=False)  # campo -> {from, to}
    corrected_by: Mapped[str] = mapped_column(EntityId("usr"), nullable=False)
    corrected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
