"""Tests for chat session and message models."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.models.user import User

# ensure chat models are registered in Base.metadata
import app.models.chat  # noqa: F401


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
async def test_chat_session_and_messages_create_and_query(async_engine, async_session_maker):
    from app.models.chat import ChatMessage, ChatSession

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        user = User(username="chatuser", email="chatuser@test.example", hashed_password="x", is_admin=False)
        session.add(user)
        await session.commit()
        await session.refresh(user)

        chat_session = ChatSession(user_id=user.id, title="My chat")
        session.add(chat_session)
        await session.commit()
        await session.refresh(chat_session)

        m1 = ChatMessage(session_id=chat_session.id, role="user", content="hi")
        m2 = ChatMessage(session_id=chat_session.id, role="assistant", content="hello")
        session.add_all([m1, m2])
        await session.commit()

    async with async_session_maker() as session:
        res = await session.execute(select(ChatSession).where(ChatSession.title == "My chat"))
        found_session = res.scalar_one()
        assert found_session.user_id is not None

        res2 = await session.execute(
            select(ChatMessage).where(ChatMessage.session_id == found_session.id).order_by(ChatMessage.id)
        )
        msgs = res2.scalars().all()
        assert len(msgs) == 2
        assert msgs[0].role == "user"
        assert msgs[0].content == "hi"
        assert msgs[1].role == "assistant"
        assert msgs[1].content == "hello"

