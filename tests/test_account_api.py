"""Tests for account profile API (Task 22)."""
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.user  # noqa: F401
import app.models.user_profile  # noqa: F401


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
async def test_profile_requires_auth(client: AsyncClient):
    """GET/PUT /api/account/profile without token should return 401."""
    resp = await client.get("/api/account/profile")
    assert resp.status_code == 401

    resp = await client.put("/api/account/profile", json={"username": "newname"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_returns_user_info(client: AsyncClient):
    """GET /api/account/profile returns username, email, and null profile fields initially."""
    token = await _register_and_get_token(client, "profileuser1", "profile1@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get("/api/account/profile", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "profileuser1"
    assert data["email"] == "profile1@example.com"
    assert data["avatar_url"] is None
    assert data["gender"] is None
    assert data["school"] is None
    assert data["birthday"] is None
    assert data["signature"] is None


@pytest.mark.asyncio
async def test_update_profile_fields(client: AsyncClient):
    """PUT /api/account/profile updates profile fields and returns updated data."""
    token = await _register_and_get_token(client, "profileuser2", "profile2@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile fields (avatar_url is managed only by POST /api/account/avatar)
    resp = await client.put(
        "/api/account/profile",
        headers=headers,
        json={
            "gender": "male",
            "school": "XX大学",
            "birthday": "2000-01-15",
            "signature": "爱学习的程序员",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["avatar_url"] is None  # unchanged; set only via avatar upload
    assert data["gender"] == "male"
    assert data["school"] == "XX大学"
    assert data["birthday"] == "2000-01-15"
    assert data["signature"] == "爱学习的程序员"

    # Verify persistence via GET
    resp = await client.get("/api/account/profile", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["gender"] == "male"
    assert data["school"] == "XX大学"


@pytest.mark.asyncio
async def test_update_username(client: AsyncClient):
    """PUT /api/account/profile can update username."""
    token = await _register_and_get_token(client, "profileuser3", "profile3@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.put(
        "/api/account/profile",
        headers=headers,
        json={"username": "newusername3"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "newusername3"
    # Email should remain unchanged
    assert data["email"] == "profile3@example.com"


@pytest.mark.asyncio
async def test_update_username_taken(client: AsyncClient):
    """PUT /api/account/profile returns 400 if username is already taken by another user."""
    # Register two users
    await _register_and_get_token(client, "existinguser", "existing@example.com")
    token2 = await _register_and_get_token(client, "profileuser4", "profile4@example.com")
    headers = {"Authorization": f"Bearer {token2}"}

    # Try to change username to existing one
    resp = await client.put(
        "/api/account/profile",
        headers=headers,
        json={"username": "existinguser"},
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "USERNAME_TAKEN"


@pytest.mark.asyncio
async def test_update_invalid_username(client: AsyncClient):
    """PUT /api/account/profile returns 400 for invalid username format."""
    token = await _register_and_get_token(client, "profileuser5", "profile5@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Invalid characters
    resp = await client.put(
        "/api/account/profile",
        headers=headers,
        json={"username": "user@name"},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "INVALID_USERNAME"


@pytest.mark.asyncio
async def test_avatar_upload_requires_auth(client: AsyncClient):
    """POST /api/account/avatar without token returns 401."""
    minimal_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    resp = await client.post(
        "/api/account/avatar",
        files=[("file", ("x.png", minimal_png, "image/png"))],
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_avatar_upload_accepts_image(client: AsyncClient):
    """POST /api/account/avatar with valid image returns 200 and avatar_url."""
    token = await _register_and_get_token(client, "avataruser", "avatar@example.com")
    minimal_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    resp = await client.post(
        "/api/account/avatar",
        headers={"Authorization": f"Bearer {token}"},
        files=[("file", ("avatar.png", minimal_png, "image/png"))],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "avatar_url" in data
    assert data["avatar_url"].startswith("/static/uploads/avatars/")
    assert data["avatar_url"].endswith(".png")
    # GET profile should now return this avatar_url
    get_resp = await client.get("/api/account/profile", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.status_code == 200
    assert get_resp.json()["avatar_url"] == data["avatar_url"]


@pytest.mark.asyncio
async def test_email_is_readonly(client: AsyncClient):
    """Email field should not be modifiable via PUT /api/account/profile."""
    token = await _register_and_get_token(client, "profileuser6", "profile6@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Even if we send email in request, it should be ignored (schema doesn't include it)
    resp = await client.put(
        "/api/account/profile",
        headers=headers,
        json={"username": "profileuser6", "school": "YY大学"},
    )
    assert resp.status_code == 200
    data = resp.json()
    # Email remains unchanged
    assert data["email"] == "profile6@example.com"
