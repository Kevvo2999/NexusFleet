"""Fixtures de pruebas del services-service.

Se sustituyen los clientes HTTP internos por dobles para no depender de
users-service ni de vehicles-service. La base de datos es SQLite en memoria.
"""

import os
from types import SimpleNamespace

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "services_db")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("USERS_SERVICE_URL", "http://users-service:8000")
os.environ.setdefault("VEHICLES_SERVICE_URL", "http://vehicles-service:8000")
os.environ.setdefault("INTERNAL_TIMEOUT_SECONDS", "2")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.clients import UpstreamError, UpstreamNotFound
from app.core.deps import get_db
from app.main import app
from app.models import Base
from app.storage import StorageUnavailable

TEST_DATABASE_URL = "sqlite+aiosqlite://"


class FakeUsersClient:
    """Doble de users-service para la comprobación de vínculos."""

    def __init__(self) -> None:
        self.linked = True
        self.error: UpstreamError | None = None
        self.calls: list[dict] = []

    async def check_link(self, requester_org_id, provider_org_id, request_id):
        if self.error is not None:
            raise self.error
        self.calls.append(
            {
                "requester": str(requester_org_id),
                "provider": str(provider_org_id),
                "request_id": request_id,
            }
        )
        return self.linked

    async def get_names(self, organization_ids, user_ids, request_id):
        if self.error is not None:
            raise self.error
        return {
            "organizations": {value: f"Empresa {value[4]}" for value in organization_ids},
            "users": {str(value): f"Usuario {value.removeprefix("org-")[0]}" for value in user_ids},
        }

    async def close(self) -> None:
        return None


class FakeStorage:
    """Doble de MinIO."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.down = False

    async def save(self, key, content, sha256):
        if self.down:
            raise StorageUnavailable
        self.objects[key] = content

    async def load(self, key):
        if self.down:
            raise StorageUnavailable
        return self.objects[key]


class FakeVehiclesClient:
    """Doble de vehicles-service con vehículos en memoria."""

    def __init__(self) -> None:
        self.vehicles: dict[str, dict] = {}
        self.error: UpstreamError | None = None
        self.calls: list[dict] = []

    def add_vehicle(
        self,
        vehicle_id: str,
        *,
        organization_id: str,
        status: str = "AVAILABLE",
    ) -> None:
        self.vehicles[vehicle_id] = {
            "id": vehicle_id,
            "organization_id": organization_id,
            "status": status,
            "plate": "PBA-1234",
            "brand": "Toyota",
            "model": "Corolla",
        }

    async def get_vehicle(self, vehicle_id, request_id):
        if self.error is not None:
            raise self.error
        vehicle = self.vehicles.get(str(vehicle_id))
        if vehicle is None:
            raise UpstreamNotFound("vehicles-service")
        return dict(vehicle)

    async def update_status(self, vehicle_id, new_status, changed_by, request_id):
        if self.error is not None:
            raise self.error
        vehicle = self.vehicles.get(str(vehicle_id))
        if vehicle is None:
            raise UpstreamNotFound("vehicles-service")
        previous_status = vehicle["status"]
        vehicle["status"] = new_status
        self.calls.append(
            {
                "vehicle_id": str(vehicle_id),
                "previous_status": previous_status,
                "new_status": new_status,
                "changed_by": str(changed_by),
                "request_id": request_id,
            }
        )
        return {
            "vehicle": dict(vehicle),
            "previous_status": previous_status,
        }

    async def close(self) -> None:
        return None


@pytest_asyncio.fixture
async def session_factory():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def upstreams():
    return SimpleNamespace(
        users=FakeUsersClient(),
        vehicles=FakeVehiclesClient(),
        storage=FakeStorage(),
    )


@pytest_asyncio.fixture
async def client(session_factory, upstreams):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.state.users_client = upstreams.users
    app.state.vehicles_client = upstreams.vehicles
    app.state.storage = upstreams.storage
    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()
