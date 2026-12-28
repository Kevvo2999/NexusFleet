"""Esquemas de sucursales."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.schemas.ids import BranchId, OrgId

BranchName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class BranchCreateRequest(BaseModel):
    name: BranchName


class BranchUpdateRequest(BaseModel):
    name: BranchName | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def ensure_some_change(self) -> "BranchUpdateRequest":
        if self.name is None and self.is_active is None:
            raise ValueError("Debes indicar name o is_active.")
        return self


class BranchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: BranchId
    organization_id: OrgId
    name: str
    is_active: bool
    created_at: datetime


class BranchResolveRequest(BaseModel):
    organization_id: OrgId
    name: BranchName
