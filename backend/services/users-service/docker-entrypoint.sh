#!/bin/sh
set -eu

# Aplica las migraciones pendientes antes de aceptar tráfico.
alembic upgrade head

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --no-access-log
