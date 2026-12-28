"""Esquemas de avisos y dispositivos."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    id: str
    event_type: str
    entity_id: str = Field(description="Id de la orden o del incidente, según event_type")
    version: int
    title: str
    body: str
    read: bool
    created_at: datetime
    push: dict[str, int] = Field(description="Envíos push por estado", examples=[{"SENT": 2}])


class NotificationPage(BaseModel):
    notifications: list[NotificationResponse]
    unread: int
    next_before: str | None = Field(description="Cursor de la página siguiente")


class DeviceRegisterRequest(BaseModel):
    token: str = Field(min_length=8, max_length=512)
    platform: Literal["android", "ios", "web"]


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    platform: str
    updated_at: datetime
