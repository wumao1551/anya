"""Tests for chat API: streaming + history."""

import json
from unittest.mock import AsyncMock, patch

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
async def test_chat_requires_auth(client: AsyncClient):
    r = await client.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_chat_stream_and_history(client: AsyncClient):
    token = await _register_and_token(client, "chatuser")

    async def fake_stream():
        for chunk in ["你", "好"]:
            yield chunk

    with patch("app.services.llm.chat_for_user", new=AsyncMock(return_value=fake_stream())) as mock_llm:
        r = await client.post(
            "/api/chat",
            json={"message": "你好"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        # Response is SSE text; verify it contains streamed chunks
        text = r.text
        assert "data:" in text
        # payload is JSON-encoded, so chunks will appear as \u4f60\u597d in content
        assert "\\u4f60" in text and "\\u597d" in text
        mock_llm.assert_awaited_once()

    # List sessions; should have one
    r2 = await client.get(
        "/api/chat/sessions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    sessions = r2.json()
    assert len(sessions) == 1
    session_id = sessions[0]["id"]

    # List messages in that session; should have user + assistant
    r3 = await client.get(
        f"/api/chat/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r3.status_code == 200
    msgs = r3.json()
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[0]["content"] == "你好"
    assert msgs[1]["role"] == "assistant"
    assert msgs[1]["content"] == "你好"

