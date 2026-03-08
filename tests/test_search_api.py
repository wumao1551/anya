"""Tests for photo search API (upload image, call LLM vision, store record)."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.search import SearchRecord
import app.models.user  # noqa: F401
import app.models.search  # noqa: F401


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
async def test_photo_search_requires_auth(client: AsyncClient):
    # No Authorization header -> 401
    files = {"file": ("q.png", b"fake-image-bytes", "image/png")}
    r = await client.post("/api/search/photo", files=files)
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_photo_search_creates_record_and_returns_answer(
    client: AsyncClient,
    async_session_maker,
):
    token = await _register_and_token(client, "search_user")

    async def fake_chat_for_user(db, user, messages, stream: bool = False):
        assert stream is False
        # messages should contain a single multimodal user message
        assert isinstance(messages, list)
        assert len(messages) == 1
        msg = messages[0]
        assert msg.get("role") == "user"
        content = msg.get("content") or []
        # Expect text + image_url parts
        assert any(part.get("type") == "text" for part in content)
        assert any(
            part.get("type") == "image_url"
            and isinstance(part.get("image_url", {}).get("url"), str)
            and part["image_url"]["url"].startswith("data:image/")
            for part in content
        )
        return "这是图片题目的解析"

    with patch(
        "app.services.llm.chat_for_user",
        new=AsyncMock(side_effect=fake_chat_for_user),
    ):
        files = {"file": ("q.png", b"fake-image-bytes", "image/png")}
        data = {"question_text": "请解这道题"}
        r = await client.post(
            "/api/search/photo",
            files=files,
            data=data,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["answer"] == "这是图片题目的解析"
        assert isinstance(body["record_id"], int)

    # Verify DB has one SearchRecord for this user
    async with async_session_maker() as session:
        result = await session.execute(select(SearchRecord))
        records = result.scalars().all()
        assert len(records) == 1
        rec = records[0]
        assert rec.answer_text == "这是图片题目的解析"
        assert rec.image_path  # non-empty path

