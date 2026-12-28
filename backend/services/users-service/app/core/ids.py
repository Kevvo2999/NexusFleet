"""Identificadores <prefijo>-<UUIDv7> (Sección 5 del documento de diseño).

UUID v7 (RFC 9562): 48 bits de marca de tiempo en milisegundos seguidos de bits
aleatorios. Se genera sin coordinación central y es aproximadamente ordenable
por tiempo; el prefijo solo aporta legibilidad (evt-, cor-, ins-, ...).
"""

import os
import time
import uuid


def uuid7() -> uuid.UUID:
    unix_ms = time.time_ns() // 1_000_000
    raw = bytearray(unix_ms.to_bytes(6, "big") + os.urandom(10))
    raw[6] = (raw[6] & 0x0F) | 0x70  # versión 7
    raw[8] = (raw[8] & 0x3F) | 0x80  # variante RFC 4122
    return uuid.UUID(bytes=bytes(raw))


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid7()}"


def parse_id(prefix: str, value: object) -> str:
    """Devuelve el identificador canónico ``<prefijo>-<uuid>`` o lanza ValueError.

    También admite el UUID sin prefijo de las versiones anteriores, que aún puede
    llegar en una sesión abierta o en un evento que esperaba en la cola.
    """
    text = str(value)
    start = f"{prefix}-"
    return start + str(uuid.UUID(text[len(start):] if text.startswith(start) else text))
