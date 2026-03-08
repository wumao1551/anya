"""Tests for user-based provider dispatch (DB credential + decrypt)."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.models.user import User
from app.models.user_api_credential import UserApiCredential
from app.services.llm import chat_for_user
from app.utils.crypto import encrypt_api_key
from app import config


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
async def test_chat_for_user_uses_default_provider_and_decrypted_key(async_engine, async_session_maker):
    with patch.object(config.settings, "credentials_encryption_key", "test-key"):
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with async_session_maker() as db:
            user = User(username="u", email="u@test.example", hashed_password="x", is_admin=False, default_provider="glm")
            db.add(user)
            await db.commit()
            await db.refresh(user)

            encrypted = encrypt_api_key("sk-plain", config.settings.credentials_encryption_key)
            cred = UserApiCredential(user_id=user.id, provider="glm", api_key_encrypted=encrypted)
            db.add(cred)
            await db.commit()

            with patch("app.services.glm.chat", new=AsyncMock(return_value="ok")) as mock_chat:
                out = await chat_for_user(db, user, [{"role": "user", "content": "hi"}], stream=False)
                assert out == "ok"
                mock_chat.assert_awaited_once()
                kwargs = mock_chat.call_args.kwargs
                assert kwargs["api_key"] == "sk-plain"


@pytest.mark.asyncio
async def test_chat_for_user_missing_key_returns_400(async_engine, async_session_maker):
    with patch.object(config.settings, "credentials_encryption_key", "test-key"):
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with async_session_maker() as db:
            user = User(username="u2", email="u2@test.example", hashed_password="x", is_admin=False, default_provider="glm")
            db.add(user)
            await db.commit()
            await db.refresh(user)

            with pytest.raises(HTTPException) as e:
                await chat_for_user(db, user, [{"role": "user", "content": "hi"}], stream=False)
            assert e.value.status_code == 400

