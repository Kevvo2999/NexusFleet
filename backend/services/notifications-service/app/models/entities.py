"""Modelos del notifications-service.

- ``processed_events``: bandeja de entrada (inbox) para descartar duplicados.
- ``notifications``: un aviso por evento y organización.
- ``notification_reads``: qué usuario leyó cada aviso.
- ``devices``: tokens de FCM registrados por los usuarios.
- ``push_deliveries``: estado del envío push de cada aviso a cada dispositivo.
"""

from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DeliveryStatus(StrEnum):
    PENDING = "PENDING"  # por enviar o en reintento
    SENT = "SENT"  # aceptado por FCM
    SIMULATED = "SIMULATED"  # sin credenciales de Firebase: solo se registró
    DISCARDED = "DISCARDED"  # error permanente: reintentar no sirve
    FAILED = "FAILED"  # reintentos agotados; el evento quedó en la .dlq


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String(48), primary_key=True)  # evt-…
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("event_id", "organization_id", name="uq_notifications_event_org"),
        Index("ix_notifications_org_id", "organization_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # ntf-…
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[str] = mapped_column(String(48), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class NotificationRead(Base):
    __tablename__ = "notification_reads"

    notification_id: Mapped[str] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (Index("ix_devices_organization_id", "organization_id"),)

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # dev-…
    # Un token identifica una instalación de la app: pertenece a un solo usuario.
    token: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )


class PushDelivery(Base):
    __tablename__ = "push_deliveries"
    __table_args__ = (Index("ix_push_deliveries_event_id", "event_id"),)

    notification_id: Mapped[str] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"), primary_key=True
    )
    # Sin clave foránea: el historial se conserva aunque se borre el dispositivo.
    device_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=DeliveryStatus.PENDING)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
