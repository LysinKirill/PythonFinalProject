"""Shared pytest fixtures: an in-memory SQLite database and an API test client.

Every test gets a fresh database, so tests are fully isolated from each other.
"""

from collections.abc import AsyncGenerator

import pytest
from app.api.deps import get_session
from app.db.base import Base
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool


@pytest.fixture
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    """Provide an async engine bound to a fresh in-memory SQLite database."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def client(engine: AsyncEngine) -> AsyncGenerator[TestClient, None]:
    """Provide a test client whose requests run against the isolated database."""
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session() -> AsyncGenerator:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_user(client: TestClient, email: str = "alice@example.com", **kwargs) -> dict:
    """Register a user via the API and return the response payload."""
    payload = {
        "email": email,
        "full_name": kwargs.get("full_name", "Alice Example"),
        "password": kwargs.get("password", "Str0ngPass!"),
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def login(
    client: TestClient, email: str = "alice@example.com", password: str = "Str0ngPass!"
) -> str:
    """Log a user in via the API and return the JWT access token."""
    response = client.post("/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_headers(client: TestClient, email: str = "alice@example.com", **kwargs) -> dict:
    """Return Authorization headers for a freshly registered and logged-in user."""
    register_user(client, email, **kwargs)
    token = login(client, email, kwargs.get("password", "Str0ngPass!"))
    return {"Authorization": f"Bearer {token}"}


def login_headers(
    client: TestClient, email: str = "alice@example.com", password: str = "Str0ngPass!"
) -> dict:
    """Return Authorization headers for an already registered user."""
    return {"Authorization": f"Bearer {login(client, email, password)}"}
