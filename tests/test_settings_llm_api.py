"""Tests for LLM settings API (providers + encrypted credentials)."""

from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import config
from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
import app.models.user  # noqa: F401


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
async def test_settings_llm_requires_auth(client: AsyncClient):
    r = await client.get("/api/settings/llm")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_settings_llm_read_write_default_provider_and_credentials(client: AsyncClient):
    with patch.object(config.settings, "credentials_encryption_key", "test-key"):
        token = await _register_and_token(client, "settings_user")

        # Initially: per-capability default_provider may be null and has_key false
        r = await client.get(
            "/api/settings/llm",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        body = r.json()
        for cap in ("text", "vision", "general"):
            assert cap in body
            assert "default_provider" in body[cap]
            assert "providers" in body[cap]
            assert isinstance(body[cap]["providers"], list)

        # Set default provider for text capability
        r2 = await client.put(
            "/api/settings/llm/default",
            json={"text": "glm"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 200
        assert r2.json()["text"] == "glm"

        # Save credential; should NOT return plaintext api_key
        r3 = await client.put(
            "/api/settings/llm/credentials",
            json={"provider": "glm", "api_key": "sk-test-123"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r3.status_code == 200
        data = r3.json()
        assert data["provider"] == "glm"
        assert data["has_key"] is True
        assert "api_key" not in data

        # Read settings: provider has_key true; text default is glm
        r4 = await client.get(
            "/api/settings/llm",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r4.status_code == 200
        body2 = r4.json()
        assert body2["text"]["default_provider"] == "glm"
        glm_status = [p for p in body2["text"]["providers"] if p["provider"] == "glm"][0]
        assert glm_status["has_key"] is True

        # PUT config (base_url, model_name per capability)
        r_config = await client.put(
            "/api/settings/llm/config",
            json={
                "capability_type": "text",
                "provider": "glm",
                "base_url": None,
                "model_name": "glm-4-flash",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r_config.status_code == 200
        r_get = await client.get(
            "/api/settings/llm",
            headers={"Authorization": f"Bearer {token}"},
        )
        glm_text = [p for p in r_get.json()["text"]["providers"] if p["provider"] == "glm"][0]
        assert glm_text["model_name"] == "glm-4-flash"

        # Delete credential
        r5 = await client.delete(
            "/api/settings/llm/credentials/glm",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r5.status_code == 200
        assert r5.json()["provider"] == "glm"
        assert r5.json()["has_key"] is False

