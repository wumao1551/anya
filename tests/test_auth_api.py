"""Tests for auth API (register, login)."""
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.user  # noqa: F401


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


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    """Register new user -> 200 + access_token; login same user -> 200 + token."""
    r = await client.post(
        "/api/auth/register",
        json={"username": "alice", "password": "secret123"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert data.get("token_type", "").lower() == "bearer"

    r2 = await client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "secret123"},
    )
    assert r2.status_code == 200
    data2 = r2.json()
    assert "access_token" in data2


@pytest.mark.asyncio
async def test_register_duplicate_username_returns_400(client: AsyncClient):
    """Duplicate username registration returns 400."""
    await client.post(
        "/api/auth/register",
        json={"username": "bob", "password": "pass"},
    )
    r = await client.post(
        "/api/auth/register",
        json={"username": "bob", "password": "other"},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_me_with_valid_token_returns_200(client: AsyncClient):
    """GET /api/auth/me with valid Bearer token returns 200 and user info."""
    r = await client.post(
        "/api/auth/register",
        json={"username": "meuser", "password": "pass"},
    )
    token = r.json()["access_token"]
    r2 = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    data = r2.json()
    assert data["username"] == "meuser"
    assert "id" in data
    assert data["is_admin"] is False


@pytest.mark.asyncio
async def test_me_without_token_returns_401(client: AsyncClient):
    """GET /api/auth/me without token returns 401."""
    r = await client.get("/api/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_with_invalid_token_returns_401(client: AsyncClient):
    """GET /api/auth/me with invalid token returns 401."""
    r = await client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert r.status_code == 401
