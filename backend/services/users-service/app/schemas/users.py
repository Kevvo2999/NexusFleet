"""Esquemas de usuarios."""

from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from app.models import UserRole
from app.schemas.ids import OrgId, UserId


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: SecretStr
    role: UserRole

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return value.lower().strip()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        if not 8 <= len(value.get_secret_value()) <= 128:
            raise ValueError("La contraseña debe tener entre 8 y 128 caracteres.")
        return value


class UserUpdateRequest(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def ensure_some_change(self) -> "UserUpdateRequest":
        if self.role is None and self.is_active is None:
            raise ValueError("Debes indicar role o is_active.")
        return self


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UserId
    organization_id: OrgId
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
