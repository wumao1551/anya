"""Tests for wrong questions update API: reviewed status and notes."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.homework import HomeworkRecord
from app.models.search import SearchRecord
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


async def _create_wrong_question_via_search(client: AsyncClient, token: str, async_session_maker):
    """Create a wrong question from a search record, return its id."""
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == "u_wq"))
        user = result.scalar_one()
        search_record = SearchRecord(
            user_id=user.id,
            image_path="uploads/1/q.png",
            question_text="题目",
            answer_text="答案",
        )
        session.add(search_record)
        await session.commit()
        await session.refresh(search_record)

    r = await client.post(
        "/api/wrong-questions",
        json={
            "source": "search",
            "source_id": search_record.id,
            "question_summary": "导数题",
            "detail_json": {"note": "易错"},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    return r.json()["id"]


@pytest.mark.asyncio
async def test_update_requires_auth(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_wq")
    wq_id = await _create_wrong_question_via_search(client, token, async_session_maker)
    r = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"reviewed": True},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_update_mark_reviewed(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_wq")
    wq_id = await _create_wrong_question_via_search(client, token, async_session_maker)
    r = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"reviewed": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["reviewed"] is True
    assert data["id"] == wq_id

    # List should show reviewed=True
    r2 = await client.get("/api/wrong-questions", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 200
    items = r2.json()
    assert len(items) == 1
    assert items[0]["reviewed"] is True


@pytest.mark.asyncio
async def test_update_unmark_reviewed(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_wq")
    wq_id = await _create_wrong_question_via_search(client, token, async_session_maker)
    # First mark as reviewed
    await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"reviewed": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    # Then unmark
    r = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"reviewed": False},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    assert r.json()["reviewed"] is False


@pytest.mark.asyncio
async def test_update_notes(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_wq")
    wq_id = await _create_wrong_question_via_search(client, token, async_session_maker)
    r = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"notes": "易错点：换元时忽略了区间变换"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["notes"] == "易错点：换元时忽略了区间变换"

    # Update notes again
    r2 = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"notes": "已掌握"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    assert r2.json()["notes"] == "已掌握"


@pytest.mark.asyncio
async def test_update_reviewed_and_notes_together(client: AsyncClient, async_session_maker):
    token = await _register_and_token(client, "u_wq")
    wq_id = await _create_wrong_question_via_search(client, token, async_session_maker)
    r = await client.put(
        f"/api/wrong-questions/{wq_id}",
        json={"reviewed": True, "notes": "今日复习完成"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["reviewed"] is True
    assert data["notes"] == "今日复习完成"


@pytest.mark.asyncio
async def test_update_not_found(client: AsyncClient):
    token = await _register_and_token(client, "u_wq")
    r = await client.put(
        "/api/wrong-questions/99999",
        json={"reviewed": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 404
