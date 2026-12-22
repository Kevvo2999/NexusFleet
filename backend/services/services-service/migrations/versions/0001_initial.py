"""Migración inicial: solicitudes de servicio e historial de estados.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

service_type = sa.Enum(
    "WASH",
    "MAINTENANCE",
    name="service_type",
    native_enum=False,
)
service_status = sa.Enum(
    "PENDING",
    "ACCEPTED",
    "IN_PROGRESS",
    "COMPLETED",
    "REJECTED",
    "CANCELLED",
    name="service_status",
    native_enum=False,
)

ACTIVE_STATUS_SQL = "status IN ('PENDING', 'ACCEPTED', 'IN_PROGRESS')"


def upgrade() -> None:
    op.create_table(
        "service_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("requester_org_id", sa.Uuid(), nullable=False),
        sa.Column("provider_org_id", sa.Uuid(), nullable=False),
        sa.Column("type", service_type, nullable=False),
        sa.Column(
            "status",
            service_status,
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_service_requests_vehicle_id", "service_requests", ["vehicle_id"]
    )
    op.create_index(
        "ix_service_requests_requester_org_id",
        "service_requests",
        ["requester_org_id"],
    )
    op.create_index(
        "ix_service_requests_provider_org_id",
        "service_requests",
        ["provider_org_id"],
    )
    op.create_index(
        "uq_service_requests_active_vehicle",
        "service_requests",
        ["vehicle_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE_STATUS_SQL),
    )

    op.create_table(
        "service_status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", service_status, nullable=False),
        sa.Column("to_status", service_status, nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["service_request_id"],
            ["service_requests.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_service_status_history_service_request_id",
        "service_status_history",
        ["service_request_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_service_status_history_service_request_id",
        table_name="service_status_history",
    )
    op.drop_table("service_status_history")
    op.drop_index(
        "uq_service_requests_active_vehicle",
        table_name="service_requests",
    )
    op.drop_index(
        "ix_service_requests_provider_org_id", table_name="service_requests"
    )
    op.drop_index(
        "ix_service_requests_requester_org_id", table_name="service_requests"
    )
    op.drop_index("ix_service_requests_vehicle_id", table_name="service_requests")
    op.drop_table("service_requests")
