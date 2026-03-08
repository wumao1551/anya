"""Tests for plans API: CRUD + AI generation."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.plan import Plan, PlanItem
import app.models.user  # noqa: F401
import app.models.plan  # noqa: F401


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
async def test_plans_requires_auth(client: AsyncClient):
    r = await client.get("/api/plans")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_plans_crud_for_current_user(
    client: AsyncClient,
    async_session_maker,
):
    token = await _register_and_token(client, "plan_user")

    # Create plan with initial items
    r_post = await client.post(
        "/api/plans",
        json={
            "title": "一周复习计划",
            "items": ["复习极限", "做导数题"],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_post.status_code == 200
    plan = r_post.json()
    assert plan["title"] == "一周复习计划"
    assert plan["is_ai_generated"] is False
    assert len(plan["items"]) == 2
    plan_id = plan["id"]
    item_ids = [it["id"] for it in plan["items"]]

    # List plans
    r_list = await client.get(
        "/api/plans",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_list.status_code == 200
    plans = r_list.json()
    assert len(plans) == 1
    assert plans[0]["id"] == plan_id

    # List items
    r_items = await client.get(
        f"/api/plans/{plan_id}/items",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_items.status_code == 200
    items = r_items.json()
    assert len(items) == 2

    # Add new item
    r_add_item = await client.post(
        f"/api/plans/{plan_id}/items",
        json={"content": "总结错题"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_add_item.status_code == 200
    new_item = r_add_item.json()
    assert new_item["content"] == "总结错题"
    assert new_item["done"] is False

    # Mark existing item as done
    first_item_id = item_ids[0]
    r_patch = await client.patch(
        f"/api/plans/{plan_id}/items",
        json={"item_id": first_item_id, "done": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_patch.status_code == 200
    updated = r_patch.json()
    assert updated["id"] == first_item_id
    assert updated["done"] is True
    assert updated["completed_at"] is not None

    # Verify in DB
    async with async_session_maker() as session:
        res = await session.execute(select(Plan).where(Plan.id == plan_id))
        db_plan = res.scalar_one()
        assert db_plan.title == "一周复习计划"
        res2 = await session.execute(
            select(PlanItem).where(PlanItem.plan_id == plan_id)
        )
        db_items = res2.scalars().all()
        assert len(db_items) == 3


@pytest.mark.asyncio
async def test_plans_generate_creates_ai_plan(
    client: AsyncClient,
    async_session_maker,
):
    token = await _register_and_token(client, "plan_ai_user")

    fake_plan = {
        "title": "三天极限与导数冲刺计划",
        "items": ["第1天：复习极限定理", "第2天：练习导数计算", "第3天：综合真题演练"],
    }

    async def fake_chat_for_user(db, user, messages, stream: bool = False):
        assert stream is False
        # ensure prompt asks for JSON
        payload = json.dumps(messages, ensure_ascii=False)
        assert "JSON" in payload or "json" in payload
        return json.dumps(fake_plan, ensure_ascii=False)

    with patch(
        "app.services.llm.chat_for_user",
        new=AsyncMock(side_effect=fake_chat_for_user),
    ):
        r = await client.post(
            "/api/plans/generate",
            json={"description": "三天内复习极限与导数，准备考试"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["title"] == fake_plan["title"]
        assert body["is_ai_generated"] is True
        assert [it["content"] for it in body["items"]] == fake_plan["items"]
        plan_id = body["id"]

    # Verify DB
    async with async_session_maker() as session:
        res = await session.execute(select(Plan).where(Plan.id == plan_id))
        db_plan = res.scalar_one()
        assert db_plan.is_ai_generated is True
        res2 = await session.execute(
            select(PlanItem).where(PlanItem.plan_id == plan_id)
        )
        db_items = res2.scalars().all()
        assert len(db_items) == len(fake_plan["items"])

