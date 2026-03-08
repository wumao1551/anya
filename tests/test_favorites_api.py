"""Tests for favorites API: add/remove/list favorites with material details and user isolation."""

from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.favorite import Favorite
from app.models.material import Material
from app.models.user import User
import app.models.favorite  # noqa: F401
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
async def test_favorites_requires_auth(client: AsyncClient):
    # GET without token
    r_get = await client.get("/api/materials/favorites")
    assert r_get.status_code == 401

    # POST without token
    r_post = await client.post(
        "/api/materials/favorites",
        json={"material_id": 1},
    )
    assert r_post.status_code == 401

    # DELETE without token
    r_del = await client.delete("/api/materials/favorites/1")
    assert r_del.status_code == 401


@pytest.mark.asyncio
async def test_favorites_add_list_delete_and_user_isolation(
    client: AsyncClient,
    async_session_maker,
):
    # Author user creates materials
    token_author = await _register_and_token(client, "author")
    headers_author = {"Authorization": f"Bearer {token_author}"}

    # Private material (only author visible)
    r_priv = await client.post(
        "/api/materials",
        data={
            "title": "作者私有讲义",
            "type": "link",
            "url": "https://author-private.example.com",
            "visibility": "private",
        },
        headers=headers_author,
    )
    assert r_priv.status_code == 200
    m_priv = r_priv.json()

    # Public material
    r_pub = await client.post(
        "/api/materials",
        data={
            "title": "作者公开讲义",
            "type": "link",
            "url": "https://author-public.example.com",
            "visibility": "public",
        },
        headers=headers_author,
    )
    assert r_pub.status_code == 200
    m_pub = r_pub.json()

    # Another user U1
    token_u1 = await _register_and_token(client, "u1")
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}

    # U1 cannot favorite author's private material (not visible)
    r_fail = await client.post(
        "/api/materials/favorites",
        json={"material_id": m_priv["id"]},
        headers=headers_u1,
    )
    assert r_fail.status_code == 404

    # U1 favorites author's public material
    r_fav_u1_pub = await client.post(
        "/api/materials/favorites",
        json={"material_id": m_pub["id"]},
        headers=headers_u1,
    )
    assert r_fav_u1_pub.status_code == 200
    body_u1_pub = r_fav_u1_pub.json()
    # Response should be material details
    assert body_u1_pub["id"] == m_pub["id"]
    assert body_u1_pub["title"] == "作者公开讲义"
    assert body_u1_pub["visibility"] == "public"

    # U1 creates and favorites own material
    r_u1_mat = await client.post(
        "/api/materials",
        data={
            "title": "U1 自己的资料",
            "type": "link",
            "url": "https://u1.example.com",
            "visibility": "private",
        },
        headers=headers_u1,
    )
    assert r_u1_mat.status_code == 200
    m_u1 = r_u1_mat.json()

    r_fav_u1_own = await client.post(
        "/api/materials/favorites",
        json={"material_id": m_u1["id"]},
        headers=headers_u1,
    )
    assert r_fav_u1_own.status_code == 200

    # Another user U2 favorites only author's public material
    token_u2 = await _register_and_token(client, "u2")
    headers_u2 = {"Authorization": f"Bearer {token_u2}"}

    r_fav_u2_pub = await client.post(
        "/api/materials/favorites",
        json={"material_id": m_pub["id"]},
        headers=headers_u2,
    )
    assert r_fav_u2_pub.status_code == 200

    # List favorites for U1: should see author's public + own private
    r_list_u1 = await client.get("/api/materials/favorites", headers=headers_u1)
    assert r_list_u1.status_code == 200
    favs_u1 = r_list_u1.json()
    titles_u1 = {m["title"] for m in favs_u1}
    assert titles_u1 == {"作者公开讲义", "U1 自己的资料"}

    # List favorites for U2: only author's public
    r_list_u2 = await client.get("/api/materials/favorites", headers=headers_u2)
    assert r_list_u2.status_code == 200
    favs_u2 = r_list_u2.json()
    titles_u2 = {m["title"] for m in favs_u2}
    assert titles_u2 == {"作者公开讲义"}

    # U1 deletes favorite for author's public material
    r_del_u1 = await client.delete(
        f"/api/materials/favorites/{m_pub['id']}",
        headers=headers_u1,
    )
    assert r_del_u1.status_code == 204

    # U1 favorites list now only contains own material
    r_list_u1_after = await client.get(
        "/api/materials/favorites",
        headers=headers_u1,
    )
    assert r_list_u1_after.status_code == 200
    favs_u1_after = r_list_u1_after.json()
    titles_u1_after = {m["title"] for m in favs_u1_after}
    assert titles_u1_after == {"U1 自己的资料"}

    # Deleting non-existing favorite returns 404 for U1
    r_del_missing = await client.delete(
        f"/api/materials/favorites/{m_pub['id']}",
        headers=headers_u1,
    )
    assert r_del_missing.status_code == 404

    # Verify DB favorites are per-user
    async with async_session_maker() as session:
        result_users = await session.execute(select(User))
        users = result_users.scalars().all()
        assert len(users) == 3

        result_fav = await session.execute(select(Favorite))
        fav_rows = result_fav.scalars().all()
        # U1 has 1 favorite, U2 has 1 favorite
        assert len(fav_rows) == 2
        by_user = {}
        for f in fav_rows:
            by_user.setdefault(f.user_id, set()).add(f.material_id)
        # Find ids for convenience
        u1_id = next(u.id for u in users if u.username == "u1")
        u2_id = next(u.id for u in users if u.username == "u2")
        assert by_user[u1_id] == {m_u1["id"]}
        assert by_user[u2_id] == {m_pub["id"]}

