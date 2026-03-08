"""Tests for homework grading API (pure computation per 2026-03-06: no mandatory persistence)."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.user  # noqa: F401
import app.models.homework  # noqa: F401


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
async def test_homework_grade_requires_auth(client: AsyncClient):
    body = {
        "content_type": "text",
        "content": "1) f(x)=x^2, 求导; 学生答案: f'(x)=2x.",
    }
    r = await client.post("/api/homework/grade", json=body)
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_homework_grade_returns_structured_results(client: AsyncClient):
    """Mock GLM; assert 200 and result structure. No DB persistence per 2026-03-06 pure-computation design."""
    token = await _register_and_token(client, "hw_user")

    fake_results = [
        {"question_index": 1, "correct": True, "comment": "答案正确，步骤清晰", "question_text": "f(x)=x^2 求导"},
        {"question_index": 2, "correct": False, "comment": "求导有误，少写一项", "question_text": "∫0^1 x dx"},
    ]

    async def fake_chat_for_user(db, user, messages, stream: bool = False):
        assert stream is False
        assert isinstance(messages, list)
        joined = json.dumps(messages, ensure_ascii=False)
        assert "JSON" in joined or "json" in joined
        return json.dumps(fake_results, ensure_ascii=False)

    with patch(
        "app.services.llm.chat_for_user",
        new=AsyncMock(side_effect=fake_chat_for_user),
    ):
        body = {
            "content_type": "text",
            "content": "1) f(x)=x^2, 求导; 学生答案: f'(x)=2x.\n2) ∫0^1 x dx = ?, 学生答案: 1.",
        }
        r = await client.post(
            "/api/homework/grade",
            json=body,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        resp = r.json()
        assert resp["results"] == fake_results
        for item in resp["results"]:
            assert "question_text" in item
        # Pure computation: record_id may be None (no mandatory persistence)
        assert resp.get("record_id") is None or isinstance(resp.get("record_id"), int)


@pytest.mark.asyncio
async def test_homework_grade_images_returns_structured_results(client: AsyncClient):
    """POST /api/homework/grade/images with multipart files; mock LLM; assert 200 and results."""
    token = await _register_and_token(client, "hw_img")

    fake_results = [
        {"question_index": 1, "correct": True, "comment": "正确", "question_text": "题目摘要"},
    ]

    async def fake_chat_for_user(db, user, messages, stream: bool = False):
        assert stream is False
        assert isinstance(messages, list)
        return json.dumps(fake_results, ensure_ascii=False)

    with patch(
        "app.services.llm.chat_for_user",
        new=AsyncMock(side_effect=fake_chat_for_user),
    ):
        # Minimal 1x1 PNG
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        r = await client.post(
            "/api/homework/grade/images",
            files=[("files", ("test.png", png_bytes, "image/png"))],
            data={},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        resp = r.json()
        assert resp["results"] == fake_results
        for item in resp["results"]:
            assert "question_text" in item
        assert resp.get("record_id") is None


@pytest.mark.asyncio
async def test_homework_grade_images_missing_question_text_defaults_to_empty(client: AsyncClient):
    """When LLM does not return question_text, backend uses '' and does not error."""
    token = await _register_and_token(client, "hw_img2")
    # Mock returns only three fields (no question_text)
    fake_results = [
        {"question_index": 1, "correct": False, "comment": "需订正"},
    ]

    async def fake_chat_for_user(db, user, messages, stream: bool = False):
        return json.dumps(fake_results, ensure_ascii=False)

    with patch(
        "app.services.llm.chat_for_user",
        new=AsyncMock(side_effect=fake_chat_for_user),
    ):
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        r = await client.post(
            "/api/homework/grade/images",
            files=[("files", ("test.png", png_bytes, "image/png"))],
            data={},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        resp = r.json()
        assert len(resp["results"]) == 1
        assert resp["results"][0]["question_text"] == ""
        assert resp["results"][0]["comment"] == "需订正"

