"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "services-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a services_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "services_db"
    db_user: str
    db_password: SecretStr

    # PostgreSQL puede tardar en aceptar conexiones cuando arranca el compose.
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # URLs internas de los servicios con los que se colabora.
    users_service_url: str = "http://users-service:8000"
    vehicles_service_url: str = "http://vehicles-service:8000"
    internal_timeout_seconds: float = 2.0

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
