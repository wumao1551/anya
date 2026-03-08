"""Tests for POST /api/account/password (Task 24)."""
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


async def _register_and_get_token(client: AsyncClient, username: str, email: str, password: str = "pass12345") -> str:
    """Helper to register a user and return the access token."""
    resp = await client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_change_password_requires_auth(client: AsyncClient):
    """POST /api/account/password without token should return 401."""
    resp = await client.post(
        "/api/account/password",
        json={"old_password": "old", "new_password": "new12345"}
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_change_password_wrong_old_password(client: AsyncClient):
    """POST /api/account/password with wrong old password returns 400 + WRONG_OLD_PASSWORD."""
    token = await _register_and_get_token(client, "pwduser1", "pwd1@example.com", "correct123")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/account/password",
        headers=headers,
        json={"old_password": "wrongpassword", "new_password": "newpass123"}
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "WRONG_OLD_PASSWORD"


@pytest.mark.asyncio
async def test_change_password_weak_new_password_too_short(client: AsyncClient):
    """POST /api/account/password with new password < 8 chars returns 400 + WEAK_PASSWORD."""
    token = await _register_and_get_token(client, "pwduser2", "pwd2@example.com", "pass12345")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/account/password",
        headers=headers,
        json={"old_password": "pass12345", "new_password": "short1"}
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "WEAK_PASSWORD"


@pytest.mark.asyncio
async def test_change_password_weak_no_digits(client: AsyncClient):
    """POST /api/account/password with new password without digits returns 400 + WEAK_PASSWORD."""
    token = await _register_and_get_token(client, "pwduser3", "pwd3@example.com", "pass12345")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/account/password",
        headers=headers,
        json={"old_password": "pass12345", "new_password": "onlyletters"}
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "WEAK_PASSWORD"


@pytest.mark.asyncio
async def test_change_password_weak_no_letters(client: AsyncClient):
    """POST /api/account/password with new password without letters returns 400 + WEAK_PASSWORD."""
    token = await _register_and_get_token(client, "pwduser4", "pwd4@example.com", "pass12345")
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.post(
        "/api/account/password",
        headers=headers,
        json={"old_password": "pass12345", "new_password": "12345678"}
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["code"] == "WEAK_PASSWORD"


@pytest.mark.asyncio
async def test_change_password_success_and_login_with_new(client: AsyncClient):
    """POST /api/account/password success, then can login with new password."""
    old_pwd = "oldpass123"
    new_pwd = "newpass456"
    token = await _register_and_get_token(client, "pwduser5", "pwd5@example.com", old_pwd)
    headers = {"Authorization": f"Bearer {token}"}

    # Change password
    resp = await client.post(
        "/api/account/password",
        headers=headers,
        json={"old_password": old_pwd, "new_password": new_pwd}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["detail"] == "密码已更新"

    # Try login with old password - should fail
    resp = await client.post(
        "/api/auth/login",
        json={"identifier": "pwd5@example.com", "password": old_pwd}
    )
    assert resp.status_code == 401

    # Try login with new password - should succeed
    resp = await client.post(
        "/api/auth/login",
        json={"identifier": "pwd5@example.com", "password": new_pwd}
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()
