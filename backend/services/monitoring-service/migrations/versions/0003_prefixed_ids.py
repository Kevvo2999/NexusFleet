"""Añade el prefijo a los identificadores guardados antes de esta versión.

Revision ID: 0003_prefixed_ids
Revises: 0002_incident_projections
Create Date: 2026-12-28
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_prefixed_ids"
down_revision: str | None = "0002_incident_projections"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (tabla, columna, prefijo)
COLUMNS = (
    ("order_projections", "order_id", "ord"),
    ("order_projections", "vehicle_id", "veh"),
    ("order_projections", "requester_org_id", "org"),
    ("order_projections", "provider_org_id", "org"),
    ("vehicle_projections", "vehicle_id", "veh"),
    ("vehicle_projections", "organization_id", "org"),
    ("incident_projections", "vehicle_id", "veh"),
    ("incident_projections", "order_id", "ord"),
    ("incident_projections", "owner_org_id", "org"),
    ("incident_projections", "provider_org_id", "org"),
    ("incident_projections", "workshop_org_id", "org"),
    ("state_changes", "organization_id", "org"),
)
ENTITY_PREFIXES = (("orden", "ord"), ("vehiculo", "veh"))

# Claves con identificadores dentro de state_changes.payload.
PAYLOAD_KEYS = (
    ("order_id", "ord"),
    ("vehicle_id", "veh"),
    ("[a-z_]*org_id|organization_id", "org"),
    ("created_by|changed_by", "usr"),
)
UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def upgrade() -> None:
    for table, column, prefix in COLUMNS:
        op.execute(
            f"UPDATE {table} SET {column} = '{prefix}-' || {column} WHERE {column} ~ '^{UUID}$'"
        )
    for entity_type, prefix in ENTITY_PREFIXES:
        op.execute(
            f"UPDATE state_changes SET entity_id = '{prefix}-' || entity_id, "
            f"payload = regexp_replace(payload::text, '(\"entity_id\"\\s*:\\s*\")({UUID}\")', "
            f"'\\1{prefix}-\\2')::json "
            f"WHERE entity_type = '{entity_type}' AND entity_id ~ '^{UUID}$'"
        )
    for keys, prefix in PAYLOAD_KEYS:
        op.execute(
            f"UPDATE state_changes SET payload = regexp_replace(payload::text, "
            f"'(\"({keys})\"\\s*:\\s*\")({UUID}\")', '\\1{prefix}-\\3', 'g')::json"
        )


def downgrade() -> None:
    raise NotImplementedError("Los identificadores con prefijo no se revierten.")
