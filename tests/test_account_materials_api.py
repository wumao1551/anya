"""Tests for GET /api/account/materials (Task 23)."""
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.user  # noqa: F401
import app.models.user_profile  # noqa: F401
import app.models.material  # noqa: F401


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


async def _register_and_get_token(client: AsyncClient, username: str, email: str) -> str:
    """Helper to register a user and return the access token."""
    resp = await client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "pass12345"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_account_materials_requires_auth(client: AsyncClient):
    """GET /api/account/materials without token should return 401."""
    resp = await client.get("/api/account/materials")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_account_materials_returns_only_own_materials(client: AsyncClient):
    """GET /api/account/materials returns only materials owned by current user."""
    # Register two users
    token_a = await _register_and_get_token(client, "usera", "usera@example.com")
    token_b = await _register_and_get_token(client, "userb", "userb@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates 2 materials (1 private, 1 public)
    resp = await client.post(
        "/api/materials",
        headers=headers_a,
        data={"title": "A Private", "type": "link", "url": "https://a.com/private", "visibility": "private"},
    )
    assert resp.status_code == 200
    mat_a_private_id = resp.json()["id"]

    resp = await client.post(
        "/api/materials",
        headers=headers_a,
        data={"title": "A Public", "type": "link", "url": "https://a.com/public", "visibility": "public"},
    )
    assert resp.status_code == 200
    mat_a_public_id = resp.json()["id"]

    # User B creates 1 material
    resp = await client.post(
        "/api/materials",
        headers=headers_b,
        data={"title": "B Material", "type": "link", "url": "https://b.com", "visibility": "public"},
    )
    assert resp.status_code == 200
    mat_b_id = resp.json()["id"]

    # User A's /api/account/materials should only return A's materials
    resp = await client.get("/api/account/materials", headers=headers_a)
    assert resp.status_code == 200
    data = resp.json()
    ids = [m["id"] for m in data]
    assert mat_a_private_id in ids
    assert mat_a_public_id in ids
    assert mat_b_id not in ids

    # User B's /api/account/materials should only return B's materials
    resp = await client.get("/api/account/materials", headers=headers_b)
    assert resp.status_code == 200
    data = resp.json()
    ids = [m["id"] for m in data]
    assert mat_b_id in ids
    assert mat_a_private_id not in ids
    assert mat_a_public_id not in ids


@pytest.mark.asyncio
async def test_account_materials_keyword_filter(client: AsyncClient):
    """GET /api/account/materials supports keyword filtering."""
    token = await _register_and_get_token(client, "userc", "userc@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create materials
    await client.post(
        "/api/materials",
        headers=headers,
        data={"title": "Python Tutorial", "type": "link", "url": "https://py.com", "visibility": "private"},
    )
    await client.post(
        "/api/materials",
        headers=headers,
        data={"title": "Math Notes", "type": "link", "url": "https://math.com", "visibility": "private"},
    )

    # Search with keyword
    resp = await client.get("/api/account/materials", headers=headers, params={"keyword": "Python"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["title"] == "Python Tutorial"

    resp = await client.get("/api/account/materials", headers=headers, params={"keyword": "Math"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["title"] == "Math Notes"


@pytest.mark.asyncio
async def test_account_materials_pagination(client: AsyncClient):
    """GET /api/account/materials supports pagination."""
    token = await _register_and_get_token(client, "userd", "userd@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create 5 materials
    for i in range(5):
        await client.post(
            "/api/materials",
            headers=headers,
            data={"title": f"Material {i}", "type": "link", "url": f"https://m{i}.com", "visibility": "private"},
        )

    # Page 1 with page_size=2
    resp = await client.get("/api/account/materials", headers=headers, params={"page": 1, "page_size": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2

    # Page 2 with page_size=2
    resp = await client.get("/api/account/materials", headers=headers, params={"page": 2, "page_size": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2

    # Page 3 with page_size=2 (should have 1 remaining)
    resp = await client.get("/api/account/materials", headers=headers, params={"page": 3, "page_size": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
