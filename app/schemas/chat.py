"""Pydantic schemas for chat APIs."""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: int | None = None
    message: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    session_id: int
    content: str

