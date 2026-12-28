"""Guarda en la orden la ruta de su firma en MinIO.

Las firmas nuevas van en la carpeta ``org-<uuid>``. Las anteriores conservan la
suya, sin prefijo: un objeto ya guardado no se mueve.

Revision ID: 0004_signature_key
Revises: 0003_work_and_delivery
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_signature_key"
down_revision: str | None = "0003_work_and_delivery"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("service_requests", sa.Column("signature_key", sa.String(length=128)))
    op.execute(
        "UPDATE service_requests "
        "SET signature_key = provider_org_id || '/blobs/' || signature_sha256 || '.png' "
        "WHERE signature_sha256 IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("service_requests", "signature_key")
