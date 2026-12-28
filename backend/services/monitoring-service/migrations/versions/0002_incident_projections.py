"""Proyección de incidentes.

Revision ID: 0002_incident_projections
Revises: 0001_initial
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_incident_projections"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "incident_projections",
        sa.Column("incident_id", sa.String(length=64), primary_key=True),
        sa.Column("vehicle_id", sa.String(length=64), nullable=False),
        sa.Column("plate", sa.String(length=32), nullable=False),
        sa.Column("order_id", sa.String(length=64), nullable=True),
        sa.Column("owner_org_id", sa.String(length=64), nullable=False),
        sa.Column("provider_org_id", sa.String(length=64), nullable=True),
        sa.Column("workshop_org_id", sa.String(length=64), nullable=True),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("last_event_id", sa.String(length=48), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_incident_projections_owner", "incident_projections", ["owner_org_id"])
    op.create_index("ix_incident_projections_provider", "incident_projections", ["provider_org_id"])
    op.create_index("ix_incident_projections_workshop", "incident_projections", ["workshop_org_id"])


def downgrade() -> None:
    op.drop_table("incident_projections")
