"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "users-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a users_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "users_db"
    db_user: str
    db_password: SecretStr

    # PostgreSQL puede tardar en aceptar conexiones cuando arranca el compose.
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # Firma y vigencia de los JWT emitidos por este servicio.
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    # Firebase Authentication como proveedor de identidad federado.
    # Si no se define el proyecto, /auth/firebase responde 503.
    firebase_project_id: str | None = None
    firebase_jwks_url: str = (
        "https://www.googleapis.com/service_accounts/v1/jwk/"
        "securetoken@system.gserviceaccount.com"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def database_url(self) -> str:
        """Construye la URL de SQLAlchemy sin exponer la contraseña en logs."""
        password = quote(self.db_password.get_secret_value(), safe="")
        return (
            f"postgresql+asyncpg://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    """Devuelve una única instancia de la configuración."""
    return Settings()
