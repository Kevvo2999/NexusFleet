"""Modelos de organizaciones, usuarios y vínculos entre organizaciones."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.ids import new_id
from app.models.base import Base
from app.models.enums import LinkStatus, OrganizationType, UserRole
from app.models.types import EntityId


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(
        EntityId("org"), primary_key=True, default=lambda: new_id("org")
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    type: Mapped[OrganizationType] = mapped_column(
        Enum(OrganizationType, name="organization_type", native_enum=False),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    users: Mapped[list["User"]] = relationship(back_populates="organization")


class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (
        UniqueConstraint("organization_id", "name_key", name="uq_branches_org_name"),
    )

    id: Mapped[str] = mapped_column(
        EntityId("suc"), primary_key=True, default=lambda: new_id("suc")
    )
    organization_id: Mapped[str] = mapped_column(
        EntityId("org"), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Nombre en minúsculas: "Quito Norte" y "quito norte" son la misma sucursal.
    # casefold puede alargar el texto ("ß" pasa a "ss").
    name_key: Mapped[str] = mapped_column(String(240), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        EntityId("usr"), primary_key=True, default=lambda: new_id("usr")
    )
    organization_id: Mapped[str] = mapped_column(
        EntityId("org"),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    # Nulo para usuarios que solo inician sesión con Firebase.
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # UID de Firebase Authentication; se enlaza en el primer inicio de sesión.
    firebase_uid: Mapped[str | None] = mapped_column(
        String(128), nullable=True, unique=True
    )
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", native_enum=False), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    organization: Mapped[Organization] = relationship(back_populates="users")


class OrganizationLink(Base):
    __tablename__ = "organization_links"
    __table_args__ = (
        UniqueConstraint(
            "requester_org_id",
            "provider_org_id",
            name="uq_organization_links_pair",
        ),
        Index("ix_organization_links_provider", "provider_org_id"),
    )

    id: Mapped[str] = mapped_column(
        EntityId("lnk"), primary_key=True, default=lambda: new_id("lnk")
    )
    requester_org_id: Mapped[str] = mapped_column(
        EntityId("org"),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_org_id: Mapped[str] = mapped_column(
        EntityId("org"),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[LinkStatus] = mapped_column(
        Enum(LinkStatus, name="organization_link_status", native_enum=False),
        nullable=False,
        default=LinkStatus.ACTIVE,
        server_default=LinkStatus.ACTIVE.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
