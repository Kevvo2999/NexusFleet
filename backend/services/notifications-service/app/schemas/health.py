"""Esquemas de respuesta del endpoint de salud."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = Field(examples=["ok"])
    service: str = Field(examples=["notifications-service"])
    version: str = Field(examples=["0.3.0"])
    database: Literal["up", "down"] = Field(examples=["up"])
    request_id: str = Field(examples=["3f6c2c8b9d5e4a6f8b1c2d3e4f5a6b7c"])
    timestamp: datetime
