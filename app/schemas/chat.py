"""Pydantic schemas for chat APIs."""

from datetime import datetime
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: int | None = None
    message: str = Field(..., min_length=1)


class ChatSessionSummary(BaseModel):
    id: int
    title: str | None = None
    created_at: datetime


class ChatMessageItem(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

