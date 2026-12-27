"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "notifications-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a notifications_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "notifications_db"
    db_user: str
    db_password: SecretStr
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # Consumo de eventos desde RabbitMQ. Sin URL, el consumidor no arranca.
    rabbitmq_url: str | None = None
    events_exchange: str = "nexus.eventos"
    consumer_queue: str = "nexus.notificaciones.eventos"
    consumer_prefetch: int = 10
    dead_letter_exchange: str = "nexus.dlx"
    # Esperas entre reintentos. Agotadas todas, el mensaje va a la cola .dlq.
    retry_delays_seconds: tuple[int, ...] = (1, 10, 60)
    # Red de seguridad: entregas sin confirmar (p. ej. si el proceso se cae).
    consumer_delivery_limit: int = 5

    # Envío push. Si el archivo de la cuenta de servicio existe se usa FCM;
    # si no, el envío es simulado (queda registrado como SIMULATED).
    firebase_credentials_path: str = "/run/firebase/service-account.json"
    fcm_timeout_seconds: float = 5.0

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
