FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Usuario sin privilegios para ejecutar el servicio.
RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./
COPY migrations ./migrations
COPY docker-entrypoint.sh ./
COPY app ./app

RUN chmod +x docker-entrypoint.sh && chown -R app:app /app
USER app

EXPOSE 8000

# Las migraciones se aplican al arrancar y después se lanza uvicorn.
ENTRYPOINT ["./docker-entrypoint.sh"]
