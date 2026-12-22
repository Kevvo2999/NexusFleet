"""Migración inicial: vehículos e historial de estados.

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

vehicle_status = sa.Enum(
    "AVAILABLE",
    "IN_SERVICE",
    "IN_MAINTENANCE",
    "OUT_OF_SERVICE",
    name="vehicle_status",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("plate", sa.String(length=32), nullable=False),
        sa.Column("brand", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("branch", sa.String(length=120), nullable=False),
        sa.Column(
            "status",
            vehicle_status,
            nullable=False,
            server_default="AVAILABLE",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "plate",
            name="uq_vehicles_org_plate",
        ),
    )
    op.create_index("ix_vehicles_organization_id", "vehicles", ["organization_id"])
    op.create_index(
        "ix_vehicles_org_status", "vehicles", ["organization_id", "status"]
    )
    op.create_index(
        "ix_vehicles_org_branch", "vehicles", ["organization_id", "branch"]
    )

    op.create_table(
        "vehicle_status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", vehicle_status, nullable=False),
        sa.Column("to_status", vehicle_status, nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_vehicle_status_history_vehicle_id",
        "vehicle_status_history",
        ["vehicle_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_vehicle_status_history_vehicle_id",
        table_name="vehicle_status_history",
    )
    op.drop_table("vehicle_status_history")
    op.drop_index("ix_vehicles_org_branch", table_name="vehicles")
    op.drop_index("ix_vehicles_org_status", table_name="vehicles")
    op.drop_index("ix_vehicles_organization_id", table_name="vehicles")
    op.drop_table("vehicles")
