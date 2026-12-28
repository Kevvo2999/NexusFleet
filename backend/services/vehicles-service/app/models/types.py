"""Tipo de columna para identificadores ``<prefijo>-<UUIDv7>``."""

import uuid

from sqlalchemy import Uuid
from sqlalchemy.types import TypeDecorator

from app.events.ids import parse_id


class EntityId(TypeDecorator):
    """PostgreSQL guarda el UUID nativo (16 bytes) y Python usa el texto con prefijo.

    El prefijo es constante en cada columna: guardarlo en cada fila solo
    ocuparía espacio e índice.
    """

    impl = Uuid(as_uuid=True)
    cache_ok = True

    def __init__(self, prefix: str) -> None:
        super().__init__()
        self.prefix = prefix

    def process_bind_param(self, value: str | None, dialect) -> uuid.UUID | None:
        if value is None:
            return None
        return uuid.UUID(parse_id(self.prefix, value)[len(self.prefix) + 1 :])

    def process_result_value(self, value: uuid.UUID | None, dialect) -> str | None:
        return None if value is None else f"{self.prefix}-{value}"
