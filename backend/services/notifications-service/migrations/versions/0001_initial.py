"""Migración inicial de notifications_db.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamp(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "processed_events",
        sa.Column("event_id", sa.String(length=48), primary_key=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        _timestamp("processed_at"),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=48), primary_key=True),
        sa.Column("organization_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=48), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("entity_version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _timestamp("created_at"),
        sa.UniqueConstraint("event_id", "organization_id", name="uq_notifications_event_org"),
    )
    op.create_index("ix_notifications_org_id", "notifications", ["organization_id", "id"])
    op.create_table(
        "notification_reads",
        sa.Column(
            "notification_id",
            sa.String(length=48),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("user_id", sa.String(length=64), primary_key=True),
        _timestamp("read_at"),
    )
    op.create_table(
        "devices",
        sa.Column("id", sa.String(length=48), primary_key=True),
        sa.Column("token", sa.String(length=512), nullable=False, unique=True),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("organization_id", sa.String(length=64), nullable=False),
        _timestamp("updated_at"),
    )
    op.create_index("ix_devices_organization_id", "devices", ["organization_id"])
    op.create_table(
        "push_deliveries",
        sa.Column(
            "notification_id",
            sa.String(length=48),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("device_id", sa.String(length=48), primary_key=True),
        sa.Column("event_id", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=120), nullable=True),
        _timestamp("updated_at"),
    )
    op.create_index("ix_push_deliveries_event_id", "push_deliveries", ["event_id"])


def downgrade() -> None:
    op.drop_table("push_deliveries")
    op.drop_table("devices")
    op.drop_table("notification_reads")
    op.drop_table("notifications")
    op.drop_table("processed_events")
