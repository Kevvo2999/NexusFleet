"""Logging estructurado en JSON con el request-id en cada línea."""

import json
import logging
import re
import sys
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings

# El request-id vive en el contexto de la petición actual.
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


# El navegador envía el access token en la URL del WebSocket y uvicorn la registra.
_URL_TOKEN = re.compile(r"([?&]token=)[^&\s\"']+")


def _hide_token(text: str) -> str:
    return _URL_TOKEN.sub(r"\1***", text)


def set_request_id(value: str) -> Token:
    return _request_id_ctx.set(value)


def reset_request_id(token: Token) -> None:
    _request_id_ctx.reset(token)


def get_request_id() -> str:
    return _request_id_ctx.get()


class RequestIdFilter(logging.Filter):
    """Agrega el request-id actual a todos los registros de log."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonFormatter(logging.Formatter):
    """Formatea cada registro como una línea JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": getattr(record, "service", get_settings().service_name),
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": _hide_token(record.getMessage()),
        }

        # Campos opcionales usados en los logs de acceso y de errores.
        for field in (
            "event",
            "method",
            "path",
            "status_code",
            "duration_ms",
            "upstream",
            "target",
            "error_type",
        ):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["exception"] = _hide_token(self.formatException(record.exc_info))

        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    """Configura el logger raíz y hace que uvicorn use el mismo formato."""
    settings = get_settings()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
