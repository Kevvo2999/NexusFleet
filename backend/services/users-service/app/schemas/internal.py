"""Esquemas de comprobación interna de vínculos."""

from uuid import UUID

from pydantic import BaseModel, Field


class LinkCheckResponse(BaseModel):
    linked: bool


class NamesRequest(BaseModel):
    organization_ids: list[UUID] = Field(default_factory=list, max_length=2000)
    user_ids: list[UUID] = Field(default_factory=list, max_length=2000)


class NamesResponse(BaseModel):
    organizations: dict[UUID, str]
    users: dict[UUID, str]
