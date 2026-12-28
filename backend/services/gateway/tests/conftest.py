"""Fixtures de pruebas del gateway.

Se sustituyen los clientes HTTP reales por dobles que capturan las cabeceras
reenviadas, de modo que se puede comprobar la validación del JWT y la limpieza
de cabeceras sin levantar los microservicios.
"""

import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET", "gateway-test-secret-0123456789abcdef")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("USERS_SERVICE_URL", "http://users-service:8000")
os.environ.setdefault("VEHICLES_SERVICE_URL", "http://vehicles-service:8000")
os.environ.setdefault("SERVICES_SERVICE_URL", "http://services-service:8000")
os.environ.setdefault("MONITORING_SERVICE_URL", "http://monitoring-service:8000")
os.environ.setdefault("NOTIFICATIONS_SERVICE_URL", "http://notifications-service:8000")
os.environ.setdefault("INCIDENTS_SERVICE_URL", "http://incidents-service:8000")

import httpx
import jwt
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import app

settings = get_settings()


class FakeUpstream:
    """Doble de un microservicio interno."""

    def __init__(self, name: str = "users-service") -> None:
        self.name = name
        self.calls: list[dict] = []
        self.headers: dict[str, str] = {}
        self.response_status = 200
        self.response_body: dict = {"ok": True}

    async def forward(self, method, path, headers, query, body):
        self.calls.append(
            {
                "method": method,
                "path": path,
                "headers": headers,
                "query": list(query),
                "body": body,
            }
        )
        self.headers = {key.lower(): value for key, value in headers.items()}
        return httpx.Response(
            self.response_status,
            json=self.response_body,
            headers={"content-type": "application/json"},
        )

    async def get_health(self, request_id):
        return httpx.Response(
            200,
            json={"status": "ok", "service": self.name},
        )

    async def close(self) -> None:
        return None


def make_token(
    *,
    user_id: str = "11111111-1111-1111-1111-111111111111",
    organization_id: str = "22222222-2222-2222-2222-222222222222",
    role: str = "ADMIN",
    token_type: str = "access",
    expires_in: int = 900,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "organization_id": organization_id,
        "role": role,
        "type": token_type,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


@pytest_asyncio.fixture
async def upstream() -> FakeUpstream:
    return FakeUpstream("users-service")


@pytest_asyncio.fixture
async def vehicles_upstream() -> FakeUpstream:
    return FakeUpstream("vehicles-service")


@pytest_asyncio.fixture
async def services_upstream() -> FakeUpstream:
    return FakeUpstream("services-service")


@pytest_asyncio.fixture
async def monitoring_upstream() -> FakeUpstream:
    return FakeUpstream("monitoring-service")


@pytest_asyncio.fixture
async def notifications_upstream() -> FakeUpstream:
    return FakeUpstream("notifications-service")


@pytest_asyncio.fixture
async def incidents_upstream() -> FakeUpstream:
    return FakeUpstream("incidents-service")


@pytest_asyncio.fixture
async def client(
    upstream,
    vehicles_upstream,
    services_upstream,
    monitoring_upstream,
    notifications_upstream,
    incidents_upstream,
):
    app.state.users_client = upstream
    app.state.vehicles_client = vehicles_upstream
    app.state.services_client = services_upstream
    app.state.monitoring_client = monitoring_upstream
    app.state.notifications_client = notifications_upstream
    app.state.incidents_client = incidents_upstream
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
