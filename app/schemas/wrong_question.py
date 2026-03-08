"""Pydantic schemas for wrong questions."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class WrongQuestionBase(BaseModel):
    source: Literal["search", "homework"]
    source_id: int
    question_summary: str
    detail_json: dict | None = None


class WrongQuestionCreate(WrongQuestionBase):
    """JSON body for POST (no file). Multipart uses Form + File in router."""

    answer_text: str | None = None
    question_text: str | None = None


class WrongQuestionUpdate(BaseModel):
    """Partial update: reviewed and notes (optional)."""

    reviewed: bool | None = None
    notes: str | None = None


class WrongQuestionResponse(WrongQuestionBase):
    id: int
    reviewed: bool = False
    notes: str | None = None
    created_at: datetime | None = None
    answer_text: str | None = None
    question_text: str | None = None
    has_image: bool = False
