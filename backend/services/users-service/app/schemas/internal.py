"""Esquemas de comprobación interna de vínculos."""


from pydantic import BaseModel, Field

from app.schemas.ids import OrgId, UserId


class LinkCheckResponse(BaseModel):
    linked: bool


class NamesRequest(BaseModel):
    organization_ids: list[OrgId] = Field(default_factory=list, max_length=2000)
    user_ids: list[UserId] = Field(default_factory=list, max_length=2000)


class NamesResponse(BaseModel):
    organizations: dict[str, str]
    users: dict[str, str]
