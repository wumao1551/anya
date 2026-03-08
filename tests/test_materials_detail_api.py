"""Tests for material detail, update, delete API."""

from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.material import Material
from app.models.user import User

import app.models.user  # noqa: F401
import app.models.material  # noqa: F401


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
async def client(async_engine, async_session_maker, tmp_path, monkeypatch):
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
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=fastapi_app),
            base_url="http://test",
        ) as ac:
            yield ac
    finally:
        os.chdir(cwd)
        fastapi_app.dependency_overrides.clear()


async def _register_and_token(client: AsyncClient, username: str) -> str:
    r = await client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": "pass12345"},
    )
    assert r.status_code == 200
    return r.json()["access_token"]


async def _make_admin(client: AsyncClient, async_session_maker, username: str) -> str:
    """Register user and set is_admin=True, return token."""
    token = await _register_and_token(client, username)
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == username))
        user = result.scalar_one()
        user.is_admin = True
        await session.commit()
    return token


@pytest.mark.asyncio
async def test_get_material_detail_requires_auth(client: AsyncClient):
    r = await client.get("/api/materials/1")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_get_material_detail_own_visible(client: AsyncClient):
    token = await _register_and_token(client, "owner1")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "我的私有资料",
            "type": "link",
            "url": "https://example.com/private",
            "visibility": "private",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    r = await client.get(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == mid
    assert body["title"] == "我的私有资料"
    assert body["visibility"] == "private"


@pytest.mark.asyncio
async def test_get_material_detail_public_visible_to_other_user(client: AsyncClient):
    token_a = await _register_and_token(client, "user_a")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "A 的公开资料",
            "type": "link",
            "url": "https://example.com/public",
            "visibility": "public",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    token_b = await _register_and_token(client, "user_b")
    r = await client.get(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r.status_code == 200
    assert r.json()["title"] == "A 的公开资料"


@pytest.mark.asyncio
async def test_get_material_detail_private_not_visible_to_other(client: AsyncClient):
    token_a = await _register_and_token(client, "user_a")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "A 的私有资料",
            "type": "link",
            "url": "https://example.com/private",
            "visibility": "private",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    token_b = await _register_and_token(client, "user_b")
    r = await client.get(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_get_material_not_found(client: AsyncClient):
    token = await _register_and_token(client, "u1")
    r = await client.get(
        "/api/materials/99999",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_patch_material_owner_success(client: AsyncClient):
    token = await _register_and_token(client, "owner1")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "原始标题",
            "type": "link",
            "url": "https://example.com/original",
            "visibility": "private",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    r = await client.patch(
        f"/api/materials/{mid}",
        json={"title": "新标题", "description": "更新后的描述", "visibility": "public"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "新标题"
    assert body["description"] == "更新后的描述"
    assert body["visibility"] == "public"

    r_get = await client.get(f"/api/materials/{mid}", headers={"Authorization": f"Bearer {token}"})
    assert r_get.status_code == 200
    assert r_get.json()["title"] == "新标题"


@pytest.mark.asyncio
async def test_patch_material_non_owner_forbidden(client: AsyncClient):
    token_a = await _register_and_token(client, "user_a")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "A 的资料",
            "type": "link",
            "url": "https://example.com/a",
            "visibility": "public",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    token_b = await _register_and_token(client, "user_b")
    r = await client.patch(
        f"/api/materials/{mid}",
        json={"title": "B 想改标题"},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_delete_material_owner_success(client: AsyncClient):
    token = await _register_and_token(client, "owner1")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "待删除资料",
            "type": "link",
            "url": "https://example.com/delete",
            "visibility": "private",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    r = await client.delete(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 204

    r_get = await client.get(f"/api/materials/{mid}", headers={"Authorization": f"Bearer {token}"})
    assert r_get.status_code == 404


@pytest.mark.asyncio
async def test_delete_material_admin_can_delete_any(client: AsyncClient, async_session_maker):
    token_a = await _register_and_token(client, "user_a")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "A 的资料，管理员删除",
            "type": "link",
            "url": "https://example.com/a",
            "visibility": "public",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    admin_token = await _make_admin(client, async_session_maker, "admin_user")
    r = await client.delete(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r.status_code == 204

    r_get = await client.get(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_get.status_code == 404


@pytest.mark.asyncio
async def test_delete_material_non_owner_non_admin_forbidden(client: AsyncClient):
    token_a = await _register_and_token(client, "user_a")
    r_create = await client.post(
        "/api/materials",
        data={
            "title": "A 的资料",
            "type": "link",
            "url": "https://example.com/a",
            "visibility": "public",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_create.status_code == 200
    mid = r_create.json()["id"]

    token_b = await _register_and_token(client, "user_b")
    r = await client.delete(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r.status_code == 403

    r_get = await client.get(
        f"/api/materials/{mid}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_get.status_code == 200
