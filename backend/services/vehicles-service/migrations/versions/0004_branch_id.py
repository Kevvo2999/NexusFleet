"""El vehículo referencia su sucursal por identificador.

El texto anterior se conserva en ``branch``. Al arrancar, el servicio pide a
users-service la sucursal de cada texto y completa ``branch_id``.

Revision ID: 0004_branch_id
Revises: 0003_vehicle_blocks
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_branch_id"
down_revision: str | None = "0003_vehicle_blocks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vehicles", sa.Column("branch_id", sa.Uuid()))
    op.alter_column("vehicles", "branch", existing_type=sa.String(length=120), nullable=True)
    op.drop_index("ix_vehicles_org_branch", table_name="vehicles")
    op.create_index("ix_vehicles_org_branch", "vehicles", ["organization_id", "branch_id"])


def downgrade() -> None:
    raise NotImplementedError("Los vehículos nuevos ya no guardan la sucursal como texto.")
