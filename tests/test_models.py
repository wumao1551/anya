"""Tests for ORM models."""
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.models.base import Base
from app.models.user import User


@pytest.fixture
def async_engine():
    """In-memory SQLite engine for tests."""
    return create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )


@pytest.fixture
def async_session_maker(async_engine):
    """Async session factory."""
    return async_sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )


@pytest.mark.asyncio
async def test_user_create_and_query(async_engine, async_session_maker):
    """Create tables, add User, query and assert username exists."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(
            username="testuser",
            email="testuser@example.com",
            hashed_password="hashed",
            is_admin=False,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == "testuser"))
        found = result.scalar_one()
        assert found.username == "testuser"
        assert found.email == "testuser@example.com"
        assert found.hashed_password == "hashed"
        assert found.is_admin is False
        assert found.id is not None
        assert found.created_at is not None
