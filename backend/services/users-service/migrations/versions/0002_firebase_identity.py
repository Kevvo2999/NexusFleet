"""Identidad federada con Firebase Authentication.

- ``users.firebase_uid``: UID de Firebase, único y opcional.
- ``users.password_hash`` pasa a ser opcional para cuentas que solo usan Firebase.

Revision ID: 0002_firebase_identity
Revises: 0001_initial
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_firebase_identity"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("firebase_uid", sa.String(length=128), nullable=True),
    )
    op.create_unique_constraint("uq_users_firebase_uid", "users", ["firebase_uid"])
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(length=255),
        nullable=True,
    )


def downgrade() -> None:
    # Solo es reversible si todas las cuentas tienen contraseña local.
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(length=255),
        nullable=False,
    )
    op.drop_constraint("uq_users_firebase_uid", "users", type_="unique")
    op.drop_column("users", "firebase_uid")
