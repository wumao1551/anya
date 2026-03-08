"""Tests for chat session management API: create, rename, delete."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.chat  # noqa: F401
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


async def _register_and_token(client: AsyncClient, username: str = "u1") -> str:
    r = await client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": "pass12345"},
    )
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_create_session_requires_auth(client: AsyncClient):
    r = await client.post("/api/chat/sessions", json={})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_create_session_empty_body(client: AsyncClient):
    token = await _register_and_token(client, "s1")
    r = await client.post(
        "/api/chat/sessions",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "id" in data
    assert data["title"] is None
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_session_with_title(client: AsyncClient):
    token = await _register_and_token(client, "s2")
    r = await client.post(
        "/api/chat/sessions",
        json={"title": "My First Chat"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "id" in data
    assert data["title"] == "My First Chat"
    assert "created_at" in data


@pytest.mark.asyncio
async def test_rename_session_success(client: AsyncClient):
    token = await _register_and_token(client, "s3")
    # Create session
    r1 = await client.post(
        "/api/chat/sessions",
        json={"title": "Old Title"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200
    session_id = r1.json()["id"]

    # Rename
    r2 = await client.put(
        f"/api/chat/sessions/{session_id}",
        json={"title": "New Title"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    data = r2.json()
    assert data["id"] == session_id
    assert data["title"] == "New Title"

    # List sessions confirms new title
    r3 = await client.get("/api/chat/sessions", headers={"Authorization": f"Bearer {token}"})
    assert r3.status_code == 200
    sessions = r3.json()
    assert len(sessions) >= 1
    found = next(s for s in sessions if s["id"] == session_id)
    assert found["title"] == "New Title"


@pytest.mark.asyncio
async def test_rename_session_not_found(client: AsyncClient):
    token = await _register_and_token(client, "s4")
    r = await client.put(
        "/api/chat/sessions/99999",
        json={"title": "Any"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delete_session_success(client: AsyncClient):
    token = await _register_and_token(client, "s5")
    # Create session
    r1 = await client.post(
        "/api/chat/sessions",
        json={"title": "To Delete"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200
    session_id = r1.json()["id"]

    # Delete
    r2 = await client.delete(
        f"/api/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 204

    # Session no longer in list
    r3 = await client.get("/api/chat/sessions", headers={"Authorization": f"Bearer {token}"})
    assert r3.status_code == 200
    sessions = r3.json()
    ids = [s["id"] for s in sessions]
    assert session_id not in ids

    # GET messages returns 404
    r4 = await client.get(
        f"/api/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r4.status_code == 404


@pytest.mark.asyncio
async def test_delete_session_not_found(client: AsyncClient):
    token = await _register_and_token(client, "s6")
    r = await client.delete(
        "/api/chat/sessions/99999",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delete_session_cascades_messages(client: AsyncClient):
    """Deleting a session removes all its messages."""
    token = await _register_and_token(client, "s7")
    # Create session and send a message (creates messages)
    r1 = await client.post(
        "/api/chat/sessions",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200
    session_id = r1.json()["id"]

    # Send a chat message to create user + assistant messages
    from unittest.mock import AsyncMock, patch

    async def fake_stream():
        yield "hi"

    with patch("app.services.llm.chat_for_user", new=AsyncMock(return_value=fake_stream())):
        r2 = await client.post(
            "/api/chat",
            json={"session_id": session_id, "message": "hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r2.status_code == 200

    # Verify messages exist
    r3 = await client.get(
        f"/api/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r3.status_code == 200
    msgs = r3.json()
    assert len(msgs) >= 1

    # Delete session
    r4 = await client.delete(
        f"/api/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r4.status_code == 204

    # Session and messages gone
    r5 = await client.get(
        f"/api/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r5.status_code == 404
