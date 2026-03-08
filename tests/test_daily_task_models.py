"""Tests for DailyTask model."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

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


@pytest.mark.asyncio
async def test_create_daily_tasks_and_query_by_date(async_engine, async_session_maker):
    """Create multiple tasks for a date, query and verify order."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(
            username="taskuser",
            email="taskuser@example.com",
            hashed_password="hash",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        test_date = date(2026, 3, 7)

        task1 = DailyTask(
            user_id=user.id,
            date=test_date,
            content="上午：复习极限与连续",
            done=False,
            order_index=1,
        )
        task2 = DailyTask(
            user_id=user.id,
            date=test_date,
            content="晚上：完成 10 道定积分练习",
            done=False,
            order_index=2,
        )
        task3 = DailyTask(
            user_id=user.id,
            date=test_date,
            content="睡前：复习错题",
            done=False,
            order_index=3,
        )
        session.add_all([task1, task2, task3])
        await session.commit()

        result = await session.execute(
            select(DailyTask)
            .where(DailyTask.user_id == user.id, DailyTask.date == test_date)
            .order_by(DailyTask.order_index)
        )
        tasks = result.scalars().all()

        assert len(tasks) == 3
        assert tasks[0].content == "上午：复习极限与连续"
        assert tasks[0].order_index == 1
        assert tasks[1].content == "晚上：完成 10 道定积分练习"
        assert tasks[1].order_index == 2
        assert tasks[2].content == "睡前：复习错题"
        assert tasks[2].order_index == 3


@pytest.mark.asyncio
async def test_update_done_and_order_index(async_engine, async_session_maker):
    """Update done status and order_index, verify changes."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(
            username="updateuser",
            email="updateuser@example.com",
            hashed_password="hash",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        test_date = date(2026, 3, 8)

        task1 = DailyTask(
            user_id=user.id,
            date=test_date,
            content="任务A",
            done=False,
            order_index=1,
        )
        task2 = DailyTask(
            user_id=user.id,
            date=test_date,
            content="任务B",
            done=False,
            order_index=2,
        )
        session.add_all([task1, task2])
        await session.commit()
        await session.refresh(task1)
        await session.refresh(task2)

        task1.done = True
        task1.order_index = 2
        task2.order_index = 1
        await session.commit()

        result = await session.execute(
            select(DailyTask)
            .where(DailyTask.user_id == user.id, DailyTask.date == test_date)
            .order_by(DailyTask.order_index)
        )
        tasks = result.scalars().all()

        assert len(tasks) == 2
        assert tasks[0].content == "任务B"
        assert tasks[0].order_index == 1
        assert tasks[0].done is False
        assert tasks[1].content == "任务A"
        assert tasks[1].order_index == 2
        assert tasks[1].done is True


@pytest.mark.asyncio
async def test_daily_tasks_different_dates_isolated(async_engine, async_session_maker):
    """Tasks for different dates are isolated."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(
            username="multidate",
            email="multidate@example.com",
            hashed_password="hash",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        date1 = date(2026, 3, 9)
        date2 = date(2026, 3, 10)

        task_d1 = DailyTask(
            user_id=user.id,
            date=date1,
            content="3月9日任务",
            done=False,
            order_index=1,
        )
        task_d2 = DailyTask(
            user_id=user.id,
            date=date2,
            content="3月10日任务",
            done=True,
            order_index=1,
        )
        session.add_all([task_d1, task_d2])
        await session.commit()

        result1 = await session.execute(
            select(DailyTask).where(
                DailyTask.user_id == user.id, DailyTask.date == date1
            )
        )
        tasks1 = result1.scalars().all()
        assert len(tasks1) == 1
        assert tasks1[0].content == "3月9日任务"

        result2 = await session.execute(
            select(DailyTask).where(
                DailyTask.user_id == user.id, DailyTask.date == date2
            )
        )
        tasks2 = result2.scalars().all()
        assert len(tasks2) == 1
        assert tasks2[0].content == "3月10日任务"
        assert tasks2[0].done is True
