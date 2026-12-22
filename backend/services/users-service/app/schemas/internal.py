"""Esquemas de comprobación interna de vínculos."""

from pydantic import BaseModel


class LinkCheckResponse(BaseModel):
    linked: bool
