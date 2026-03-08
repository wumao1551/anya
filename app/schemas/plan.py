"""Pydantic schemas for study plans."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

# Re-export for POST /api/plans/generate-preview (Task 27)
# Actual schema lives in daily_task.py; alias for plan module consistency
from app.schemas.daily_task import PlanGeneratePreviewResponse as PlanPreviewResponse

__all__ = ["PlanItemSchema", "PlanSchema", "PlanPreviewResponse"]


class PlanItemSchema(BaseModel):
    id: int
    content: str
    done: bool
    completed_at: datetime | None = None

    class Config:
        from_attributes = True


class PlanSchema(BaseModel):
    id: int
    title: str
    is_ai_generated: bool
    created_at: datetime
    updated_at: datetime
    items: list[PlanItemSchema] = []

    class Config:
        from_attributes = True

