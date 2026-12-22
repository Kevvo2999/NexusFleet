"""Esquemas de autenticación."""

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator

from app.models import OrganizationType


class RegisterOrganizationRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    organization_type: OrganizationType
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: SecretStr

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


class LoginRequest(BaseModel):
    email: EmailStr
    password: SecretStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return value.lower().strip()


class FirebaseLoginRequest(BaseModel):
    """ID token emitido por Firebase Authentication en el cliente."""

    id_token: str = Field(min_length=20, max_length=4096)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
