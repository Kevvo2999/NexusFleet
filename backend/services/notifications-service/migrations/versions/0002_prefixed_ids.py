"""Añade el prefijo a los identificadores guardados antes de esta versión.

Revision ID: 0002_prefixed_ids
Revises: 0001_initial
Create Date: 2026-12-28
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_prefixed_ids"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (tabla, columna, prefijo). Los incidentes ya se guardaban como inc-…
COLUMNS = (
    ("notifications", "organization_id", "org"),
    ("notifications", "entity_id", "ord"),
    ("notification_reads", "user_id", "usr"),
    ("devices", "user_id", "usr"),
    ("devices", "organization_id", "org"),
)
UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def upgrade() -> None:
    for table, column, prefix in COLUMNS:
        op.execute(
            f"UPDATE {table} SET {column} = '{prefix}-' || {column} WHERE {column} ~ '^{UUID}$'"
        )


def downgrade() -> None:
    raise NotImplementedError("Los identificadores con prefijo no se revierten.")
