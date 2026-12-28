"""Trabajadores, trabajo realizado, entrega con firma y correcciones.

Revision ID: 0003_work_and_delivery
Revises: 0002_outbox_and_versions
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_work_and_delivery"
down_revision: str | None = "0002_outbox_and_versions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ORDER_COLUMNS = (
    ("vehicle_plate", sa.String(length=32)),
    ("vehicle_model", sa.String(length=160)),
    ("vehicle_color", sa.String(length=50)),
    ("has_baby_seat", sa.Boolean()),
    ("service", sa.String(length=500)),
    ("worker_id", sa.String(length=48)),
    ("worker_name", sa.String(length=120)),
    ("registered_by", sa.Uuid()),
    ("signer_name", sa.String(length=120)),
    ("signer_type", sa.Enum("COMPANY_EMPLOYEE", "OWNER", name="signer_type", native_enum=False, length=32)),
    ("signature_sha256", sa.String(length=64)),
    ("delivered_at", sa.DateTime(timezone=True)),
    ("delivered_by", sa.Uuid()),
)


def upgrade() -> None:
    op.create_table(
        "workers",
        sa.Column("id", sa.String(length=48), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("name_key", sa.String(length=160), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("organization_id", "name_key", name="uq_workers_org_name"),
    )
    for name, column_type in ORDER_COLUMNS:
        op.add_column("service_requests", sa.Column(name, column_type, nullable=True))
    op.create_foreign_key(
        "fk_service_requests_worker", "service_requests", "workers", ["worker_id"], ["id"]
    )
    op.create_table(
        "order_corrections",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "service_request_id",
            sa.Uuid(),
            sa.ForeignKey("service_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("corrected_by", sa.Uuid(), nullable=False),
        sa.Column(
            "corrected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("idempotency_key", sa.String(length=100), nullable=True),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("service_request_id", "version", name="uq_corrections_version"),
        sa.UniqueConstraint(
            "service_request_id", "idempotency_key", name="uq_corrections_idempotency"
        ),
    )


def downgrade() -> None:
    op.drop_table("order_corrections")
    op.drop_constraint("fk_service_requests_worker", "service_requests", type_="foreignkey")
    for name, _ in reversed(ORDER_COLUMNS):
        op.drop_column("service_requests", name)
    op.drop_table("workers")
