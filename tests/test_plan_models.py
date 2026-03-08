"""Tests for plan and plan item models."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.models.user import User

# ensure plan models are registered in Base.metadata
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


@pytest.mark.asyncio
async def test_plan_and_items_create_and_query(async_engine, async_session_maker):
    from app.models.plan import Plan, PlanItem

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(username="plan_user", email="plan_user@test.example", hashed_password="x", is_admin=False)
        session.add(user)
        await session.commit()
        await session.refresh(user)

        plan = Plan(user_id=user.id, title="一周高数复习计划", is_ai_generated=True)
        session.add(plan)
        await session.commit()
        await session.refresh(plan)

        item1 = PlanItem(plan_id=plan.id, content="复习极限与连续", done=False)
        item2 = PlanItem(plan_id=plan.id, content="练习导数计算题", done=True)
        session.add_all([item1, item2])
        await session.commit()

    async with async_session_maker() as session:
        res = await session.execute(
            select(Plan).where(Plan.title == "一周高数复习计划")
        )
        found_plan = res.scalar_one()
        assert found_plan.user_id is not None
        assert found_plan.is_ai_generated is True

        res2 = await session.execute(
            select(PlanItem)
            .where(PlanItem.plan_id == found_plan.id)
            .order_by(PlanItem.id)
        )
        items = res2.scalars().all()
        assert len(items) == 2
        assert items[0].content.startswith("复习")
        assert items[0].done is False
        assert items[1].done is True

