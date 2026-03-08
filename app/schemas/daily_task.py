"""Pydantic schemas for daily tasks."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class DailyTaskItem(BaseModel):
    """A single daily task item in request/response."""

    id: int | None = None
    content: str = Field(..., min_length=1, max_length=500)
    done: bool = False
    order: int = Field(..., ge=1)


class DailyTaskResponse(BaseModel):
    """Response item for a daily task."""

    id: int
    content: str
    done: bool
    order: int


class DailyTasksSnapshot(BaseModel):
    """Request body for PUT /api/daily-tasks: full snapshot of tasks for a date."""

    tasks: list[DailyTaskItem]


class PlanGenerateRequest(BaseModel):
    """Request body for POST /api/plans/generate (preview only, no DB write)."""

    goal: str = Field(..., min_length=1, description="学习目标/内容范围")
    start_date: date = Field(..., description="起始日期")
    days: int = Field(..., ge=1, le=365, description="持续天数")
    include_review: bool = Field(..., description="是否包含错题复习")
    daily_hours: float | None = Field(
        None, ge=0.5, le=12, description="每日可用学习时长"
    )
    overflow_strategy: Literal["R1", "R2", "R3"] = Field(
        "R2", description="超时处理策略: R1=削减任务, R2=自动平摊(默认), R3=仅提示"
    )


class GeneratedTaskItem(BaseModel):
    """A single task in the generated preview."""

    content: str
    suggested_order: int


class GeneratedDayPlan(BaseModel):
    """Tasks for a single day in the generated preview."""

    date: date
    tasks: list[GeneratedTaskItem]


class PlanGeneratePreviewResponse(BaseModel):
    """Response for POST /api/plans/generate: preview only."""

    preview: list[GeneratedDayPlan]
