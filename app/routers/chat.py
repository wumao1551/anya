"""Chat API: streaming chat and history."""

import json
from collections.abc import AsyncGenerator
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import ChatMessageItem, ChatRequest, ChatSessionSummary
from app.services import llm

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_class=StreamingResponse)
async def chat(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    # Reuse or create session
    if body.session_id is not None:
        res = await db.execute(
            select(ChatSession).where(
                ChatSession.id == body.session_id,
                ChatSession.user_id == current_user.id,
            )
        )
        session = res.scalar_one_or_none()
        if session is None:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        session = ChatSession(user_id=current_user.id, title=None)
        db.add(session)
        await db.commit()
        await db.refresh(session)

    # Persist user message
    user_msg = ChatMessage(session_id=session.id, role="user", content=body.message)
    db.add(user_msg)
    await db.flush()

    llm_stream = await llm.chat_for_user(
        db,
        current_user,
        messages=[{"role": "user", "content": body.message}],
        stream=True,
    )

    async def event_stream() -> AsyncGenerator[str, None]:
        full_chunks: list[str] = []
        async for chunk in llm_stream:
            full_chunks.append(chunk)
            yield "data: " + json.dumps({"content": chunk}) + "\n\n"
        if full_chunks:
            assistant_text = "".join(full_chunks)
            assistant_msg = ChatMessage(
                session_id=session.id,
                role="assistant",
                content=assistant_text,
            )
            db.add(assistant_msg)
            await db.commit()

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/sessions", response_model=List[ChatSessionSummary])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ChatSessionSummary]:
    res = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.id.desc())
    )
    sessions = res.scalars().all()
    return [
        ChatSessionSummary(id=s.id, title=s.title, created_at=s.created_at)
        for s in sessions
    ]


@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageItem])
async def list_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ChatMessageItem]:
    res = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id, ChatSession.user_id == current_user.id
        )
    )
    session = res.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")

    res2 = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.id)
    )
    msgs = res2.scalars().all()
    return [
        ChatMessageItem(
            id=m.id,
            role=m.role,
            content=m.content,
            created_at=m.created_at,
        )
        for m in msgs
    ]

