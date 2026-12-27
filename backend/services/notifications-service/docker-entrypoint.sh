#!/bin/sh
set -eu

# En volúmenes de PostgreSQL antiguos notifications_db puede no existir: el script
# de inicialización no vuelve a ejecutarse, así que se crea aquí si falta.
python -m app.core.ensure_database

# Aplica las migraciones pendientes antes de aceptar tráfico.
alembic upgrade head

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --no-access-log
