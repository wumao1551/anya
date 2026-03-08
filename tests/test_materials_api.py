"""Tests for materials API: visibility, creation (link/file), filtering and pagination."""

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
    # Ensure tables for all imported models
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Override get_db to use in-memory engine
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

    # Optionally, override working directory for file uploads if needed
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
async def test_materials_requires_auth(client: AsyncClient):
    # GET without token
    r_get = await client.get("/api/materials")
    assert r_get.status_code == 401

    # POST without token
    data = {
        "title": "教材链接",
        "type": "link",
        "url": "https://example.com/book",
        "visibility": "public",
    }
    r_post = await client.post("/api/materials", data=data)
    assert r_post.status_code == 401


@pytest.mark.asyncio
async def test_materials_create_link_and_file_and_visibility_between_users(
    client: AsyncClient,
    async_session_maker,
):
    # User A: create private & public materials
    token_a = await _register_and_token(client, "user_a")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # A - link, private
    r_a_link_private = await client.post(
        "/api/materials",
        data={
            "title": "A 私有链接",
            "description": "仅自己可见",
            "type": "link",
            "url": "https://a-private.example.com",
            "visibility": "private",
        },
        headers=headers_a,
    )
    assert r_a_link_private.status_code == 200
    body_a_private = r_a_link_private.json()
    assert body_a_private["type"] == "link"
    assert body_a_private["visibility"] == "private"
    assert body_a_private["url"] == "https://a-private.example.com"
    assert body_a_private["owner_id"] is not None

    # A - file, public
    files = {
        "file": ("notes.pdf", b"fake-pdf-bytes", "application/pdf"),
    }
    r_a_file_public = await client.post(
        "/api/materials",
        data={
            "title": "A 公共文件",
            "description": "对所有人公开",
            "type": "file",
            "visibility": "public",
        },
        files=files,
        headers=headers_a,
    )
    assert r_a_file_public.status_code == 200
    body_a_public = r_a_file_public.json()
    assert body_a_public["type"] == "file"
    assert body_a_public["visibility"] == "public"
    assert body_a_public["file_path"]
    assert "materials" in body_a_public["file_path"]
    assert body_a_public["url"] is None

    # User B: create own private & public
    token_b = await _register_and_token(client, "user_b")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    r_b_private = await client.post(
        "/api/materials",
        data={
            "title": "B 私有链接",
            "type": "link",
            "url": "https://b-private.example.com",
            "visibility": "private",
        },
        headers=headers_b,
    )
    assert r_b_private.status_code == 200

    r_b_public = await client.post(
        "/api/materials",
        data={
            "title": "B 公共链接",
            "type": "link",
            "url": "https://b-public.example.com",
            "visibility": "public",
        },
        headers=headers_b,
    )
    assert r_b_public.status_code == 200

    # List as user A: should see A-private + A-public + B-public (3)
    r_list_a = await client.get("/api/materials", headers=headers_a)
    assert r_list_a.status_code == 200
    items_a = r_list_a.json()
    titles_a = {m["title"] for m in items_a}
    assert "A 私有链接" in titles_a
    assert "A 公共文件" in titles_a
    assert "B 公共链接" in titles_a
    assert "B 私有链接" not in titles_a

    # List as user B: B-private + B-public + A-public
    r_list_b = await client.get("/api/materials", headers=headers_b)
    assert r_list_b.status_code == 200
    items_b = r_list_b.json()
    titles_b = {m["title"] for m in items_b}
    assert "B 私有链接" in titles_b
    assert "B 公共链接" in titles_b
    assert "A 公共文件" in titles_b
    assert "A 私有链接" not in titles_b

    # Verify DB row count
    async with async_session_maker() as session:
        result = await session.execute(select(Material))
        all_rows = result.scalars().all()
        assert len(all_rows) == 4


@pytest.mark.asyncio
async def test_materials_keyword_filter_and_pagination(client: AsyncClient):
    token = await _register_and_token(client, "kw_user")
    headers = {"Authorization": f"Bearer {token}"}

    # Create three materials with different titles
    titles = ["极限入门讲义", "导数精讲视频", "线性代数基础"]
    for title in titles:
        r = await client.post(
            "/api/materials",
            data={
                "title": title,
                "type": "link",
                "url": f"https://example.com/{title}",
                "visibility": "public",
            },
            headers=headers,
        )
        assert r.status_code == 200

    # Keyword "极限" should match only first
    r_kw = await client.get(
        "/api/materials",
        params={"keyword": "极限"},
        headers=headers,
    )
    assert r_kw.status_code == 200
    items_kw = r_kw.json()
    assert len(items_kw) == 1
    assert items_kw[0]["title"] == "极限入门讲义"

    # Pagination: page_size=2
    r_page1 = await client.get(
        "/api/materials",
        params={"page": 1, "page_size": 2},
        headers=headers,
    )
    assert r_page1.status_code == 200
    page1 = r_page1.json()
    assert len(page1) == 2

    r_page2 = await client.get(
        "/api/materials",
        params={"page": 2, "page_size": 2},
        headers=headers,
    )
    assert r_page2.status_code == 200
    page2 = r_page2.json()
    # 3 total, page_size 2 -> second page has 1 item
    assert len(page2) == 1

