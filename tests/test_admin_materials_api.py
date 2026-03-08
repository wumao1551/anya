"""Tests for admin materials CRUD API."""

from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.user import User
from app.models.material import Material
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
async def client(async_engine, async_session_maker, tmp_path):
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


@pytest.mark.asyncio
async def test_admin_materials_requires_admin_for_normal_user(client: AsyncClient):
    token = await _register_and_token(client, "normal_user")
    r = await client.get(
        "/api/admin/materials",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_admin_create_public_material_visible_to_normal_user(
    client: AsyncClient,
    async_session_maker,
):
    # Create admin user by registering then flipping is_admin in DB
    admin_token = await _register_and_token(client, "admin_user")
    async with async_session_maker() as session:
        res = await session.execute(select(User).where(User.username == "admin_user"))
        admin = res.scalar_one()
        admin.is_admin = True
        session.add(admin)
        await session.commit()

    # Create a normal user
    user_token = await _register_and_token(client, "student_user")

    # Admin creates a public admin material
    r_create = await client.post(
        "/api/admin/materials",
        json={
            "title": "管理员公开资料",
            "description": "面向所有人",
            "type": "link",
            "url": "https://admin.example.com/public",
            "visibility": "public",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_create.status_code == 200
    created = r_create.json()
    assert created["source"] == "admin"
    assert created["visibility"] == "public"
    assert created["title"] == "管理员公开资料"
    assert created["owner_id"] is not None  # default to admin id

    # Normal user should be able to see it via /api/materials
    r_list = await client.get(
        "/api/materials",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r_list.status_code == 200
    items = r_list.json()
    titles = {m["title"] for m in items}
    assert "管理员公开资料" in titles

    # Verify DB row is source=admin
    async with async_session_maker() as session:
        res = await session.execute(select(Material))
        mats = res.scalars().all()
        assert len(mats) == 1
        assert mats[0].source == "admin"

