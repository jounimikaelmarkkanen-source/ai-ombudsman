"""Pytest fixtures for AI-Ombudsman backend tests.

Uses an in-memory SQLite database for isolation.
Each test function gets a fresh database with seed data.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app
from app.seed.data import seed_if_empty

# In-memory SQLite for tests — faster and fully isolated
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Create a fresh in-memory SQLite engine for each test.

    Yields:
        AsyncEngine: Configured async SQLAlchemy engine.
    """
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_db(test_engine):
    """Create a test database session with seed data.

    Args:
        test_engine: The test engine fixture.

    Yields:
        AsyncSession: Active database session with demo data.
    """
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async with session_factory() as session:
        await seed_if_empty(session)
        yield session


@pytest_asyncio.fixture(scope="function")
async def client(test_db):
    """Create an AsyncClient for the FastAPI app with a test database.

    Overrides the get_db dependency to use the test database.

    Args:
        test_db: The test database session fixture.

    Yields:
        AsyncClient: HTTP client for making test requests.
    """
    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    # Clean up override after test
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def admin_client(test_db):
    """Create an AsyncClient with admin API key configured.

    Args:
        test_db: The test database session fixture.

    Yields:
        AsyncClient: HTTP client with X-Admin-Key header set.
    """
    import os
    os.environ["ADMIN_API_KEY"] = "test-admin-key-12345"

    # Reload settings to pick up the new env var
    from app.config import settings
    settings.ADMIN_API_KEY = "test-admin-key-12345"

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Admin-Key": "test-admin-key-12345"},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# Known Tampere IDs from seed data (for use in tests)
TAMPERE_ID = "550e8400-e29b-41d4-a716-446655440000"
DAYCARE_SYSTEM_ID = "650e8400-e29b-41d4-a716-446655440001"
CHATBOT_SYSTEM_ID = "650e8400-e29b-41d4-a716-446655440002"
BUILDING_PERMIT_SYSTEM_ID = "650e8400-e29b-41d4-a716-446655440003"
TRAFFIC_SYSTEM_ID = "650e8400-e29b-41d4-a716-446655440004"
SOCIAL_BENEFITS_SYSTEM_ID = "650e8400-e29b-41d4-a716-446655440005"
