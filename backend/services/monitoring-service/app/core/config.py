"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "monitoring-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a monitoring_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "monitoring_db"
    db_user: str
    db_password: SecretStr
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # Consumo de eventos desde RabbitMQ. Sin URL, el consumidor no arranca.
    rabbitmq_url: str | None = None
    events_exchange: str = "nexus.eventos"
    consumer_queue: str = "nexus.monitoreo.eventos"
    # De uno en uno: si se procesaran en paralelo, un seq posterior podría llegar
    # antes al cliente, que descartaría el anterior por creerlo repetido.
    consumer_prefetch: int = 1
    # Tras este número de entregas fallidas, el mensaje va a la cola .dlq.
    consumer_delivery_limit: int = 5
    dead_letter_exchange: str = "nexus.dlx"

    # Difusión entre réplicas. Sin Redis, la difusión es local al proceso.
    redis_url: str | None = None
    broadcast_channel: str = "nexus.monitoreo.difusion"

    # Tiempo real: cambios máximos enviados al reconectar y búfer por conexión.
    ws_backlog_limit: int = 500
    ws_queue_size: int = 256

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def database_url(self) -> str:
        password = quote(self.db_password.get_secret_value(), safe="")
        return (
            f"postgresql+asyncpg://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
