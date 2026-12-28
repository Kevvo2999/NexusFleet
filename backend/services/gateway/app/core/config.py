"""Configuración del gateway leída desde variables de entorno."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "gateway"
    environment: str = "development"
    log_level: str = "INFO"

    # URLs internas de los microservicios dentro de la red de Docker.
    users_service_url: str = "http://localhost:8001"
    vehicles_service_url: str = "http://localhost:8002"
    services_service_url: str = "http://localhost:8003"
    monitoring_service_url: str = "http://localhost:8004"
    notifications_service_url: str = "http://localhost:8005"
    incidents_service_url: str = "http://localhost:8006"
    request_timeout_seconds: float = 5.0

    # Secreto compartido con users-service para validar los JWT.
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Devuelve una única instancia de la configuración."""
    return Settings()
