"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "vehicles-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a vehicles_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "vehicles_db"
    db_user: str
    db_password: SecretStr

    # PostgreSQL puede tardar en aceptar conexiones cuando arranca el compose.
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # users-service es el dueño de las sucursales.
    users_service_url: str = "http://users-service:8000"
    internal_timeout_seconds: float = 2.0

    # Mensajería (RabbitMQ). Sin URL, el publicador de outbox no arranca.
    rabbitmq_url: str | None = None
    events_exchange: str = "nexus.eventos"
    events_audit_queue: str | None = "nexus.auditoria"
    outbox_relay_enabled: bool = True
    consumer_queue: str = "nexus.vehiculos.incidentes"
    consumer_prefetch: int = 10
    consumer_delivery_limit: int = 5
    dead_letter_exchange: str = "nexus.dlx"
    outbox_poll_interval_seconds: float = 1.0
    outbox_batch_size: int = 100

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
