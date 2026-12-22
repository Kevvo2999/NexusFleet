"""Base declarativa para los futuros modelos de negocio."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Clase base de todos los modelos de SQLAlchemy del servicio."""
