"""Tests for daily tasks API (GET/PUT /api/daily-tasks, POST /api/plans/generate-preview)."""

from datetime import date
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
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "pass12345",
        },
    )
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_daily_tasks_requires_auth(client: AsyncClient):
    """GET /api/daily-tasks without auth returns 401."""
    r = await client.get("/api/daily-tasks?date=2026-03-07")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_daily_tasks_invalid_date_format(client: AsyncClient):
    """GET /api/daily-tasks with invalid date format returns 400."""
    token = await _register_and_token(client, "dateuser")
    r = await client.get(
        "/api/daily-tasks?date=invalid",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 400
    assert "日期参数格式错误" in r.json()["detail"]


@pytest.mark.asyncio
async def test_get_daily_tasks_empty(client: AsyncClient):
    """GET /api/daily-tasks for a date with no tasks returns empty array."""
    token = await _register_and_token(client, "emptyuser")
    r = await client.get(
        "/api/daily-tasks?date=2026-03-07",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.asyncio
async def test_put_daily_tasks_creates_and_returns(client: AsyncClient, async_session_maker):
    """PUT /api/daily-tasks creates new tasks and returns them."""
    token = await _register_and_token(client, "createuser")

    tasks_payload = {
        "tasks": [
            {"id": None, "content": "任务A", "done": False, "order": 1},
            {"id": None, "content": "任务B", "done": True, "order": 2},
        ]
    }

    r = await client.put(
        "/api/daily-tasks?date=2026-03-10",
        json=tasks_payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 2
    assert body[0]["content"] == "任务A"
    assert body[0]["order"] == 1
    assert body[0]["done"] is False
    assert body[1]["content"] == "任务B"
    assert body[1]["order"] == 2
    assert body[1]["done"] is True

    r_get = await client.get(
        "/api/daily-tasks?date=2026-03-10",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_get.status_code == 200
    assert len(r_get.json()) == 2


@pytest.mark.asyncio
async def test_put_daily_tasks_update_and_delete(client: AsyncClient):
    """PUT /api/daily-tasks updates existing and deletes missing tasks."""
    token = await _register_and_token(client, "updateuser")

    r1 = await client.put(
        "/api/daily-tasks?date=2026-03-11",
        json={
            "tasks": [
                {"id": None, "content": "初始任务1", "done": False, "order": 1},
                {"id": None, "content": "初始任务2", "done": False, "order": 2},
                {"id": None, "content": "初始任务3", "done": False, "order": 3},
            ]
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200
    initial_tasks = r1.json()
    assert len(initial_tasks) == 3

    task1_id = initial_tasks[0]["id"]
    task2_id = initial_tasks[1]["id"]

    r2 = await client.put(
        "/api/daily-tasks?date=2026-03-11",
        json={
            "tasks": [
                {"id": task1_id, "content": "修改后的任务1", "done": True, "order": 2},
                {"id": task2_id, "content": "初始任务2", "done": False, "order": 1},
            ]
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    updated_tasks = r2.json()
    assert len(updated_tasks) == 2

    assert updated_tasks[0]["id"] == task2_id
    assert updated_tasks[0]["order"] == 1
    assert updated_tasks[1]["id"] == task1_id
    assert updated_tasks[1]["content"] == "修改后的任务1"
    assert updated_tasks[1]["done"] is True
    assert updated_tasks[1]["order"] == 2


@pytest.mark.asyncio
async def test_put_daily_tasks_invalid_task_id(client: AsyncClient):
    """PUT with task id that doesn't belong to user returns 400."""
    token = await _register_and_token(client, "invaliduser")

    r = await client.put(
        "/api/daily-tasks?date=2026-03-12",
        json={
            "tasks": [
                {"id": 99999, "content": "不存在的任务", "done": False, "order": 1},
            ]
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 400
    assert "任务归属错误" in r.json()["detail"]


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
async def test_generate_preview_returns_preview(client: AsyncClient):
    """POST /api/plans/generate-preview with mocked LLM returns preview."""
    token = await _register_and_token(client, "genuser")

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

    with patch("app.routers.daily_tasks.llm.chat_for_user", new_callable=AsyncMock) as mock_chat:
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
