"""Configuración del servicio leída desde variables de entorno."""

from functools import lru_cache
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "incidents-service"
    environment: str = "development"
    log_level: str = "INFO"

    # Conexión a incidents_db (una base por microservicio).
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "incidents_db"
    db_user: str
    db_password: SecretStr

    # PostgreSQL puede tardar en aceptar conexiones cuando arranca el compose.
    db_connect_retries: int = 10
    db_connect_retry_delay_seconds: float = 2.0

    # URLs internas de los servicios con los que se colabora.
    users_service_url: str = "http://users-service:8000"
    services_service_url: str = "http://services-service:8000"
    vehicles_service_url: str = "http://vehicles-service:8000"
    internal_timeout_seconds: float = 2.0

    # Mensajería (RabbitMQ). Sin URL, el publicador de outbox no arranca y los
    # eventos se acumulan en la base de datos hasta que se configure.
    rabbitmq_url: str | None = None
    events_exchange: str = "nexus.eventos"
    events_audit_queue: str | None = "nexus.auditoria"
    outbox_relay_enabled: bool = True
    outbox_poll_interval_seconds: float = 1.0
    outbox_batch_size: int = 100

    # Evidencias en MinIO (API S3). El cliente sube y descarga directamente con
    # URL prefirmadas, así que estas deben usar la dirección que él puede alcanzar.
    minio_internal_url: str = "http://minio:9000"
    minio_public_url: str = "http://localhost:9000"
    minio_root_user: str = ""
    minio_root_password: SecretStr = SecretStr("")
    evidence_bucket: str = "nexus-evidencias"
    evidence_max_bytes: int = 50 * 1024 * 1024
    evidence_url_ttl_seconds: int = 600  # máximo del diseño: 10 minutos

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
