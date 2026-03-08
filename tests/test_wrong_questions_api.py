"""Tests for wrong questions API (add/list/delete per user)."""

import io
import json

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.search import SearchRecord
from app.models.homework import HomeworkRecord
from app.models.user import User
from app.models.wrong_question import WrongQuestion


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
async def test_wrong_questions_requires_auth(client: AsyncClient):
    r = await client.get("/api/wrong-questions")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_wrong_questions_add_list_delete_for_current_user(
    client: AsyncClient,
    async_session_maker,
):
    # Register user and get token
    username = "u_wrong"
    token = await _register_and_token(client, username)

    # Find user id
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == username))
        user = result.scalar_one()

        # Create a search record as source
        search_record = SearchRecord(
            user_id=user.id,
            image_path="uploads/1/q.png",
            question_text="题目原文",
            answer_text="标准答案",
        )
        session.add(search_record)
        await session.commit()
        await session.refresh(search_record)

    detail = {"note": "学生导数步骤有误"}

    # Add wrong question from search record
    r_post = await client.post(
        "/api/wrong-questions",
        json={
            "source": "search",
            "source_id": search_record.id,
            "question_summary": "简单导数题",
            "detail_json": detail,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_post.status_code == 200
    body = r_post.json()
    assert isinstance(body["id"], int)
    assert body["source"] == "search"
    assert body["source_id"] == search_record.id
    assert body["question_summary"] == "简单导数题"
    assert body["detail_json"] == detail
    assert body.get("has_image") is False
    assert "image_path" not in body

    # List wrong questions for this user
    r_list = await client.get(
        "/api/wrong-questions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_list.status_code == 200
    items = r_list.json()
    assert len(items) == 1
    assert items[0]["id"] == body["id"]
    assert "has_image" in items[0]
    assert items[0]["has_image"] is False
    assert "image_path" not in items[0]

    # Delete the wrong question
    r_del = await client.delete(
        f"/api/wrong-questions/{body['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_del.status_code == 204

    # List again: should be empty
    r_list2 = await client.get(
        "/api/wrong-questions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_list2.status_code == 200
    items2 = r_list2.json()
    assert items2 == []


# Minimal 1x1 PNG (valid, < 2MB)
_MIN_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.mark.asyncio
async def test_post_multipart_with_image_returns_has_image(
    client: AsyncClient,
    async_session_maker,
):
    token = await _register_and_token(client, "u_img")
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == "u_img"))
        user = result.scalar_one()
        session.add(
            SearchRecord(
                user_id=user.id,
                image_path="uploads/1/q.png",
                question_text="q",
                answer_text="a",
            )
        )
        await session.commit()
        result = await session.execute(select(SearchRecord).where(SearchRecord.user_id == user.id))
        rec = result.scalar_one()

    r = await client.post(
        "/api/wrong-questions",
        data={
            "source": "search",
            "source_id": rec.id,
            "question_summary": "带图题",
            "answer_text": "解析",
        },
        files={"file": ("img.png", io.BytesIO(_MIN_PNG), "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body.get("has_image") is True
    assert "image_path" not in body

    # GET image returns 200 and image bytes
    r_img = await client.get(
        f"/api/wrong-questions/{body['id']}/image",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_img.status_code == 200
    assert r_img.headers.get("content-type", "").startswith("image/")
    assert r_img.content == _MIN_PNG


@pytest.mark.asyncio
async def test_get_image_404_when_no_image(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_noimg")
    r = await client.post(
        "/api/wrong-questions",
        json={
            "source": "homework",
            "source_id": 0,
            "question_summary": "无图题",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    wid = r.json()["id"]
    r_img = await client.get(
        f"/api/wrong-questions/{wid}/image",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_img.status_code == 404


@pytest.mark.asyncio
async def test_get_image_404_when_not_owner(
    client: AsyncClient,
    async_session_maker,
):
    token_a = await _register_and_token(client, "u_own")
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == "u_own"))
        user = result.scalar_one()
        session.add(
            SearchRecord(user_id=user.id, image_path="x", question_text="q", answer_text="a")
        )
        await session.commit()
        result = await session.execute(select(SearchRecord).where(SearchRecord.user_id == user.id))
        rec = result.scalar_one()
    r = await client.post(
        "/api/wrong-questions",
        data={
            "source": "search",
            "source_id": rec.id,
            "question_summary": "带图",
        },
        files={"file": ("x.png", io.BytesIO(_MIN_PNG), "image/png")},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r.status_code == 200
    wid = r.json()["id"]
    token_b = await _register_and_token(client, "u_other")
    r_img = await client.get(
        f"/api/wrong-questions/{wid}/image",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r_img.status_code == 404


@pytest.mark.asyncio
async def test_list_order_asc_desc(client: AsyncClient):
    token = await _register_and_token(client, "u_order")
    # Create two items (homework source_id=0, no SearchRecord needed)
    r1 = await client.post(
        "/api/wrong-questions",
        json={
            "source": "homework",
            "source_id": 0,
            "question_summary": "第一题",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r1.status_code == 200
    id1 = r1.json()["id"]
    r2 = await client.post(
        "/api/wrong-questions",
        json={
            "source": "homework",
            "source_id": 0,
            "question_summary": "第二题",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    id2 = r2.json()["id"]

    r_desc = await client.get(
        "/api/wrong-questions?order=desc",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_desc.status_code == 200
    desc_ids = [x["id"] for x in r_desc.json()]
    assert desc_ids == [id2, id1]

    r_asc = await client.get(
        "/api/wrong-questions?order=asc",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_asc.status_code == 200
    asc_ids = [x["id"] for x in r_asc.json()]
    assert asc_ids == [id1, id2]

