"""Identificadores en la API: solo se acepta la forma ``<prefijo>-<uuid>``."""

from typing import Annotated

from pydantic import StringConstraints

_UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def _entity_id(prefix: str):
    return Annotated[str, StringConstraints(pattern=f"^{prefix}-{_UUID}$")]


OrgId = _entity_id("org")
UserId = _entity_id("usr")
BranchId = _entity_id("suc")
VehicleId = _entity_id("veh")
HistoryId = _entity_id("hst")
