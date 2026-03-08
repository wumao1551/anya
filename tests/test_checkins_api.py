"""
Tests for checkins API.

NOTE: The checkins API has been redesigned as of Task 16 (2026-03-07).
The old "manual check-in" API (POST /api/checkins, GET /api/checkins with date params)
has been replaced with the new "stats" API (GET /api/checkins/stats?month=YYYY-MM).

The new design derives check-in status from daily_tasks completion status.
See test_checkins_stats_api.py for the current tests.

This file is kept for reference and backwards compatibility testing if needed.
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base


@pytest.fixture
def async_engine():
    return create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)


@pytest.fixture
def async_session_maker(async_engine):
    return async_sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )


@pytest.fixture
async def client(async_engine, async_session_maker):
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with async_session_maker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=fastapi_app),
        base_url="http://test",
    ) as ac:
        yield ac
    fastapi_app.dependency_overrides.clear()


async def _register_and_token(client: AsyncClient, username: str = "u1") -> str:
    r = await client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "pass12345",
        },
    )
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_checkins_stats_endpoint_exists(client: AsyncClient):
    """Verify the new stats endpoint is available (requires auth)."""
    r = await client.get("/api/checkins/stats?month=2026-03")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_checkins_stats_with_auth(client: AsyncClient):
    """Verify the new stats endpoint works with auth."""
    token = await _register_and_token(client, "checkin_test_user")
    r = await client.get(
        "/api/checkins/stats?month=2026-03",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert "month" in body
    assert "days" in body
    assert "stats" in body
