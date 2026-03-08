"""Tests for checkins stats API (GET /api/checkins/stats)."""

from datetime import date, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.checkin import Checkin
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
async def test_checkin_stats_requires_auth(client: AsyncClient):
    """GET /api/checkins/stats without auth returns 401."""
    r = await client.get("/api/checkins/stats?month=2026-03")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_checkin_stats_invalid_month_format(client: AsyncClient):
    """GET /api/checkins/stats with invalid month format returns 400."""
    token = await _register_and_token(client, "monthuser")
    r = await client.get(
        "/api/checkins/stats?month=invalid",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 400
    assert "月份参数格式错误" in r.json()["detail"]


@pytest.mark.asyncio
async def test_checkin_stats_empty_month(client: AsyncClient):
    """GET /api/checkins/stats with no tasks returns all days unchecked."""
    token = await _register_and_token(client, "emptymonth")
    r = await client.get(
        "/api/checkins/stats?month=2026-02",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["month"] == "2026-02"
    assert len(body["days"]) == 28
    assert all(not d["checked"] for d in body["days"])
    assert body["stats"]["current_streak"] == 0
    assert body["stats"]["total_checked_days"] == 0


@pytest.mark.asyncio
async def test_checkin_stats_with_completed_tasks(client: AsyncClient, async_session_maker):
    """
    Create daily_tasks for certain dates, mark some as all-done.
    Verify stats reflect correct check-in status.
    """
    token = await _register_and_token(client, "taskuser")

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.username == "taskuser")
        )
        user = result.scalar_one()

        d1 = date(2026, 3, 1)
        d2 = date(2026, 3, 2)
        d3 = date(2026, 3, 3)

        session.add(DailyTask(user_id=user.id, date=d1, content="任务1", done=True, order_index=1))
        session.add(DailyTask(user_id=user.id, date=d1, content="任务2", done=True, order_index=2))

        session.add(DailyTask(user_id=user.id, date=d2, content="任务A", done=True, order_index=1))
        session.add(DailyTask(user_id=user.id, date=d2, content="任务B", done=False, order_index=2))

        session.add(DailyTask(user_id=user.id, date=d3, content="任务X", done=True, order_index=1))

        await session.commit()

    r = await client.get(
        "/api/checkins/stats?month=2026-03",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()

    days_map = {d["date"]: d["checked"] for d in body["days"]}
    assert days_map["2026-03-01"] is True
    assert days_map["2026-03-02"] is False
    assert days_map["2026-03-03"] is True


@pytest.mark.asyncio
async def test_checkin_stats_lazy_creates_past_snapshots(
    client: AsyncClient, async_session_maker
):
    """
    For past dates without checkin records, the API should lazily create them.
    Subsequent queries should reuse the persisted records.
    """
    token = await _register_and_token(client, "lazyuser")

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.username == "lazyuser")
        )
        user = result.scalar_one()

        past_date = date(2026, 1, 15)
        session.add(DailyTask(
            user_id=user.id, date=past_date, content="旧任务", done=True, order_index=1
        ))
        await session.commit()

        count_before = await session.execute(
            select(Checkin).where(Checkin.user_id == user.id)
        )
        assert len(count_before.scalars().all()) == 0

    r = await client.get(
        "/api/checkins/stats?month=2026-01",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()

    days_map = {d["date"]: d["checked"] for d in body["days"]}
    assert days_map["2026-01-15"] is True

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.username == "lazyuser")
        )
        user = result.scalar_one()
        count_after = await session.execute(
            select(Checkin).where(Checkin.user_id == user.id, Checkin.date == date(2026, 1, 15))
        )
        checkin = count_after.scalar_one_or_none()
        assert checkin is not None
        assert checkin.checked is True
        assert checkin.total_tasks == 1
        assert checkin.completed_tasks == 1


@pytest.mark.asyncio
async def test_checkin_stats_current_streak(client: AsyncClient, async_session_maker):
    """Test current_streak calculation with consecutive completed days ending today."""
    token = await _register_and_token(client, "streakuser")
    today = date.today()

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.username == "streakuser")
        )
        user = result.scalar_one()

        for i in range(3):
            d = today - timedelta(days=i)
            session.add(DailyTask(
                user_id=user.id, date=d, content=f"任务{i}", done=True, order_index=1
            ))

        session.add(DailyTask(
            user_id=user.id,
            date=today - timedelta(days=3),
            content="未完成任务",
            done=False,
            order_index=1,
        ))

        await session.commit()

    r = await client.get(
        f"/api/checkins/stats?month={today.strftime('%Y-%m')}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()

    assert body["stats"]["current_streak"] == 3


@pytest.mark.asyncio
async def test_checkin_stats_last_7_days(client: AsyncClient, async_session_maker):
    """Test last_7_days_checked calculation."""
    token = await _register_and_token(client, "last7user")
    today = date.today()

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.username == "last7user")
        )
        user = result.scalar_one()

        for i in [0, 1, 3, 5]:
            d = today - timedelta(days=i)
            session.add(DailyTask(
                user_id=user.id, date=d, content=f"任务{i}", done=True, order_index=1
            ))

        await session.commit()

    r = await client.get(
        f"/api/checkins/stats?month={today.strftime('%Y-%m')}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()

    assert body["stats"]["last_7_days_checked"] == 4
