"""Fixtures del incidents-service: SQLite en memoria y dobles de los demás servicios."""

import os

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("MINIO_ROOT_USER", "minio-test")
os.environ.setdefault("MINIO_ROOT_PASSWORD", "minio-test-secret")

from types import SimpleNamespace

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.clients import UpstreamError, UpstreamNotFound
from app.core.config import get_settings
from app.core.deps import get_db
from app.main import app
from app.models import Base
from app.storage import EvidenceStorage, StorageUnavailable
from tests.helpers import ORDER_ID, ORG_RENT, ORG_SHOP, ORG_WASH, OTHER_VEHICLE_ID, VEHICLE_ID


class FakeUpstream:
    def __init__(self, items: dict[str, dict]) -> None:
        self.items = items
        self.down = False

    async def get(self, resource_id, request_id):
        if self.down:
            raise UpstreamError("servicio-de-prueba")
        if str(resource_id) not in self.items:
            raise UpstreamNotFound("servicio-de-prueba")
        return self.items[str(resource_id)]


class FakeUsers:
    def __init__(self) -> None:
        self.linked = {(ORG_RENT, ORG_SHOP), (ORG_RENT, ORG_WASH)}

    async def is_linked(self, requester, provider, request_id):
        return (str(requester), str(provider)) in self.linked


class FakeStorage(EvidenceStorage):
    """Firma URL reales; el contenido del bucket se simula."""

    def __init__(self) -> None:
        super().__init__(get_settings())
        self.objects: dict[str, tuple[str, int]] = {}
        self.down = False

    async def is_stored(self, key, *, sha256, size):
        if self.down:
            raise StorageUnavailable
        return self.objects.get(key) == (sha256, size)


@pytest_asyncio.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def deps():
    order = {
        "id": ORDER_ID,
        "vehicle_id": VEHICLE_ID,
        "requester_org_id": ORG_RENT,
        "provider_org_id": ORG_WASH,
    }
    return SimpleNamespace(
        vehicles=FakeUpstream(
            {
                VEHICLE_ID: {"organization_id": ORG_RENT, "plate": "PBA-1234"},
                OTHER_VEHICLE_ID: {"organization_id": ORG_RENT, "plate": "PBB-5678"},
            }
        ),
        orders=FakeUpstream({ORDER_ID: order}),
        storage=FakeStorage(),
    )


@pytest_asyncio.fixture
async def client(session_factory, deps):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.state.vehicles_client = deps.vehicles
    app.state.users_client = FakeUsers()
    app.state.orders_client = deps.orders
    app.state.storage = deps.storage
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()
