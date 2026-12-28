"""Bloqueos de disponibilidad por incidentes graves.

Revision ID: 0003_vehicle_blocks
Revises: 0002_outbox_and_versions
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_vehicle_blocks"
down_revision: str | None = "0002_outbox_and_versions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vehicle_blocks",
        sa.Column("incident_id", sa.String(length=48), primary_key=True),
        sa.Column(
            "vehicle_id",
            sa.Uuid(),
            sa.ForeignKey("vehicles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("incident_version", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_vehicle_blocks_vehicle_id", "vehicle_blocks", ["vehicle_id"])


def downgrade() -> None:
    op.drop_table("vehicle_blocks")
