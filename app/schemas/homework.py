"""Pydantic schemas for homework grading."""

from typing import Literal

from pydantic import BaseModel


class QuestionResult(BaseModel):
    question_index: int
    correct: bool
    comment: str
    question_text: str = ""  # 题目摘要/题干，从图片识别或概括，供错题集展示


class HomeworkGradeRequest(BaseModel):
    content_type: Literal["text"]
    content: str


class HomeworkGradeResponse(BaseModel):
    """Pure computation: results only. record_id omitted per 2026-03-06 design (no mandatory persistence)."""
    record_id: int | None = None
    results: list[QuestionResult]

