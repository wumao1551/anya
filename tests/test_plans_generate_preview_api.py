"""Tests for POST /api/plans/generate-preview: AI plan preview, no DB persist."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.daily_task import DailyTask
from app.models.user import User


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
async def test_generate_preview_requires_auth(client: AsyncClient):
    """POST /api/plans/generate-preview without auth returns 401."""
    r = await client.post(
        "/api/plans/generate-preview",
        json={
            "goal": "学习微积分",
            "start_date": "2026-03-07",
            "days": 3,
            "include_review": True,
            "overflow_strategy": "R2",
        },
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_generate_preview_returns_correct_format_and_does_not_persist(
    client: AsyncClient,
    async_session_maker,
):
    """
    POST /api/plans/generate-preview: mock LLM returns preview structure.
    Verify response format and that NO new DailyTask records are written to DB.
    """
    token = await _register_and_token(client, "genpreview")

    # Count DailyTask records before
    async with async_session_maker() as session:
        before = await session.execute(select(DailyTask))
        count_before = len(before.scalars().all())

    mock_llm_response = '''{
        "preview": [
            {
                "date": "2026-03-07",
                "tasks": [
                    {"content": "复习极限", "suggested_order": 1},
                    {"content": "做练习题", "suggested_order": 2}
                ]
            },
            {
                "date": "2026-03-08",
                "tasks": [
                    {"content": "复习导数", "suggested_order": 1}
                ]
            }
        ]
    }'''

    with patch(
        "app.routers.daily_tasks.llm.chat_for_user",
        new_callable=AsyncMock,
    ) as mock_chat:
        mock_chat.return_value = mock_llm_response
        r = await client.post(
            "/api/plans/generate-preview",
            json={
                "goal": "学习微积分",
                "start_date": "2026-03-07",
                "days": 2,
                "include_review": False,
                "overflow_strategy": "R2",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

    assert r.status_code == 200
    body = r.json()
    assert "preview" in body
    assert len(body["preview"]) == 2
    assert body["preview"][0]["date"] == "2026-03-07"
    assert len(body["preview"][0]["tasks"]) == 2
    assert body["preview"][0]["tasks"][0]["content"] == "复习极限"
    assert body["preview"][1]["date"] == "2026-03-08"
    assert len(body["preview"][1]["tasks"]) == 1
    assert body["preview"][1]["tasks"][0]["content"] == "复习导数"

    # Verify NO new DailyTask records were written
    async with async_session_maker() as session:
        after = await session.execute(select(DailyTask))
        count_after = len(after.scalars().all())
    assert count_after == count_before, "generate-preview must NOT persist to database"
