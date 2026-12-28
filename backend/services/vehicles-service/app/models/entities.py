"""Modelos de vehículos e historial de estados."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.events.ids import new_id
from app.models.base import Base
from app.models.enums import VehicleStatus
from app.models.types import EntityId


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "plate",
            name="uq_vehicles_org_plate",
        ),
        Index("ix_vehicles_org_status", "organization_id", "status"),
        Index("ix_vehicles_org_branch", "organization_id", "branch_id"),
    )

    id: Mapped[str] = mapped_column(
        EntityId("veh"), primary_key=True, default=lambda: new_id("veh")
    )
    organization_id: Mapped[str] = mapped_column(
        EntityId("org"), nullable=False, index=True
    )
    plate: Mapped[str] = mapped_column(String(32), nullable=False)
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    # Sucursal en users-service. Solo es nula mientras se vincula un vehículo antiguo.
    branch_id: Mapped[str | None] = mapped_column(EntityId("suc"))
    # Nombre escrito a mano antes de que existieran las sucursales.
    legacy_branch: Mapped[str | None] = mapped_column("branch", String(120))
    status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", native_enum=False),
        nullable=False,
        default=VehicleStatus.AVAILABLE,
        server_default=VehicleStatus.AVAILABLE.value,
    )
    # Número de versión de la entidad (orden de cambios sin reloj global).
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    history: Mapped[list["VehicleStatusHistory"]] = relationship(
        back_populates="vehicle",
        cascade="all, delete-orphan",
    )


class VehicleStatusHistory(Base):
    __tablename__ = "vehicle_status_history"

    id: Mapped[str] = mapped_column(
        EntityId("hst"), primary_key=True, default=lambda: new_id("hst")
    )
    vehicle_id: Mapped[str] = mapped_column(
        EntityId("veh"),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", native_enum=False),
        nullable=False,
    )
    to_status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", native_enum=False),
        nullable=False,
    )
    changed_by: Mapped[str] = mapped_column(EntityId("usr"), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )

    vehicle: Mapped[Vehicle] = relationship(back_populates="history")


class VehicleBlock(Base):
    """Incidente grave que impide marcar el vehículo como disponible.

    ``incident_version`` descarta eventos repetidos o tardíos: solo se aplica uno
    más reciente que el último visto de ese incidente.
    """

    __tablename__ = "vehicle_blocks"

    incident_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(
        EntityId("veh"), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_version: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False)
