"""Base declarativa de los modelos del monitoring-service."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Clase base de todos los modelos de SQLAlchemy del servicio."""
