"""Migración inicial de incidents_db: incidentes, historial, evidencias y outbox.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0001_initial'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('incidents',
    sa.Column('id', sa.String(length=48), nullable=False),
    sa.Column('vehicle_id', sa.Uuid(), nullable=False),
    sa.Column('plate', sa.String(length=32), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=True),
    sa.Column('owner_org_id', sa.Uuid(), nullable=False),
    sa.Column('provider_org_id', sa.Uuid(), nullable=True),
    sa.Column('workshop_org_id', sa.Uuid(), nullable=True),
    sa.Column('reported_by_org_id', sa.Uuid(), nullable=False),
    sa.Column('reported_by', sa.Uuid(), nullable=False),
    sa.Column('type', sa.Enum('DAMAGE', 'MECHANICAL_FAILURE', 'ACCIDENT', 'THEFT', 'OTHER', name='incident_type', native_enum=False, length=32), nullable=False),
    sa.Column('severity', sa.Enum('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='incident_severity', native_enum=False, length=32), nullable=False),
    sa.Column('status', sa.Enum('REPORTED', 'IN_REVIEW', 'RESOLVED', 'CLOSED', 'DISMISSED', name='incident_status', native_enum=False, length=32), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('idempotency_key', sa.String(length=100), nullable=True),
    sa.Column('request_hash', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('reported_by_org_id', 'idempotency_key', name='uq_incidents_idempotency')
    )
    op.create_index(op.f('ix_incidents_order_id'), 'incidents', ['order_id'], unique=False)
    op.create_index('ix_incidents_owner', 'incidents', ['owner_org_id', 'id'], unique=False)
    op.create_index('ix_incidents_provider', 'incidents', ['provider_org_id', 'id'], unique=False)
    op.create_index('ix_incidents_workshop', 'incidents', ['workshop_org_id', 'id'], unique=False)
    op.create_index(op.f('ix_incidents_vehicle_id'), 'incidents', ['vehicle_id'], unique=False)
    op.create_table('outbox_events',
    sa.Column('id', sa.String(length=48), nullable=False),
    sa.Column('event_type', sa.String(length=64), nullable=False),
    sa.Column('aggregate_type', sa.String(length=32), nullable=False),
    sa.Column('aggregate_id', sa.String(length=64), nullable=False),
    sa.Column('aggregate_version', sa.Integer(), nullable=False),
    sa.Column('organization_id', sa.String(length=64), nullable=False),
    sa.Column('lamport', sa.BigInteger(), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_outbox_events_aggregate_id'), 'outbox_events', ['aggregate_id'], unique=False)
    op.create_index('ix_outbox_events_pending', 'outbox_events', ['lamport'], unique=False, postgresql_where=sa.text('published_at IS NULL'), sqlite_where=sa.text('published_at IS NULL'))
    op.create_table('diagnoses',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('incident_id', sa.String(length=48), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('author', sa.Uuid(), nullable=False),
    sa.Column('author_org_id', sa.Uuid(), nullable=False),
    sa.Column('idempotency_key', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('incident_id', 'idempotency_key', name='uq_diagnoses_idempotency'),
    sa.UniqueConstraint('incident_id', 'version', name='uq_diagnoses_version')
    )
    op.create_table('evidences',
    sa.Column('id', sa.String(length=48), nullable=False),
    sa.Column('incident_id', sa.String(length=48), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('object_key', sa.String(length=128), nullable=False),
    sa.Column('filename', sa.String(length=160), nullable=False),
    sa.Column('content_type', sa.String(length=64), nullable=False),
    sa.Column('size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.Enum('PENDING', 'READY', name='evidence_status', native_enum=False, length=32), nullable=False),
    sa.Column('uploaded_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('incident_id', 'sha256', name='uq_evidences_incident_sha256')
    )
    op.create_index('ix_evidences_sha256', 'evidences', ['sha256'], unique=False)
    op.create_table('incident_history',
    sa.Column('id', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('incident_id', sa.String(length=48), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('from_status', sa.Enum('REPORTED', 'IN_REVIEW', 'RESOLVED', 'CLOSED', 'DISMISSED', name='incident_status', native_enum=False, length=32), nullable=False),
    sa.Column('to_status', sa.Enum('REPORTED', 'IN_REVIEW', 'RESOLVED', 'CLOSED', 'DISMISSED', name='incident_status', native_enum=False, length=32), nullable=False),
    sa.Column('changed_by', sa.Uuid(), nullable=False),
    sa.Column('changed_by_org_id', sa.Uuid(), nullable=False),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('incident_id', 'version', name='uq_incident_history_version')
    )


def downgrade() -> None:
    op.drop_table("incident_history")
    op.drop_table("evidences")
    op.drop_table("diagnoses")
    op.drop_table("outbox_events")
    op.drop_table("incidents")
