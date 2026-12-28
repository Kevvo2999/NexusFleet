"""La proyección de vehículos guarda el identificador de la sucursal, no su nombre.

vehicles-service publica un evento por cada vehículo que vincula, y con él se
completa ``branch_id``.

Revision ID: 0004_branch_id
Revises: 0003_prefixed_ids
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_branch_id"
down_revision: str | None = "0003_prefixed_ids"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vehicle_projections", sa.Column("branch_id", sa.String(length=48)))
    op.drop_column("vehicle_projections", "branch")


def downgrade() -> None:
    raise NotImplementedError("El nombre de la sucursal ya no se guarda en Monitoreo.")
