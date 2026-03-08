"""Daily tasks API: per-date task management and AI plan generation preview."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.daily_task import DailyTask
from app.models.user import User
from app.schemas.daily_task import (
    DailyTaskItem,
    DailyTaskResponse,
    DailyTasksSnapshot,
    GeneratedDayPlan,
    GeneratedTaskItem,
    PlanGeneratePreviewResponse,
    PlanGenerateRequest,
)
from app.services import llm


router = APIRouter(prefix="/api/daily-tasks", tags=["daily-tasks"])


def _parse_date(date_str: str | None) -> date:
    """Parse date string in YYYY-MM-DD format."""
    if not date_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="日期参数格式错误",
            headers={"X-Error-Code": "INVALID_DATE"},
        )
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="日期参数格式错误",
            headers={"X-Error-Code": "INVALID_DATE"},
        ) from exc


@router.get("", response_model=list[DailyTaskResponse])
async def get_daily_tasks(
    date: str = Query(..., description="日期 YYYY-MM-DD"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DailyTaskResponse]:
    """Get all tasks for a specific date, ordered by order_index."""
    target_date = _parse_date(date)

    result = await db.execute(
        select(DailyTask)
        .where(DailyTask.user_id == current_user.id, DailyTask.date == target_date)
        .order_by(DailyTask.order_index)
    )
    tasks = result.scalars().all()

    return [
        DailyTaskResponse(
            id=t.id,
            content=t.content,
            done=t.done,
            order=t.order_index,
        )
        for t in tasks
    ]


@router.put("", response_model=list[DailyTaskResponse])
async def save_daily_tasks(
    body: DailyTasksSnapshot,
    date: str = Query(..., description="日期 YYYY-MM-DD"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DailyTaskResponse]:
    """
    Save full snapshot of tasks for a date.
    
    - Tasks with id: update if belongs to user and date matches
    - Tasks without id (null): create new
    - Existing tasks not in snapshot: delete
    """
    target_date = _parse_date(date)

    result = await db.execute(
        select(DailyTask).where(
            DailyTask.user_id == current_user.id, DailyTask.date == target_date
        )
    )
    existing_tasks = {t.id: t for t in result.scalars().all()}

    incoming_ids: set[int] = set()
    tasks_to_return: list[DailyTask] = []

    for item in body.tasks:
        if item.id is not None:
            if item.id not in existing_tasks:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"任务归属错误: id={item.id} 不属于当前用户或日期不匹配",
                    headers={"X-Error-Code": "TASK_OWNERSHIP_ERROR"},
                )
            task = existing_tasks[item.id]
            task.content = item.content
            task.done = item.done
            task.order_index = item.order
            task.updated_at = datetime.utcnow()
            incoming_ids.add(item.id)
            tasks_to_return.append(task)
        else:
            new_task = DailyTask(
                user_id=current_user.id,
                date=target_date,
                content=item.content,
                done=item.done,
                order_index=item.order,
            )
            db.add(new_task)
            tasks_to_return.append(new_task)

    ids_to_delete = set(existing_tasks.keys()) - incoming_ids
    if ids_to_delete:
        await db.execute(
            delete(DailyTask).where(DailyTask.id.in_(ids_to_delete))
        )

    await db.flush()

    for t in tasks_to_return:
        await db.refresh(t)

    tasks_to_return.sort(key=lambda x: x.order_index)

    return [
        DailyTaskResponse(
            id=t.id,
            content=t.content,
            done=t.done,
            order=t.order_index,
        )
        for t in tasks_to_return
    ]


generate_router = APIRouter(prefix="/api/plans", tags=["plans"])


@generate_router.post("/generate-preview", response_model=PlanGeneratePreviewResponse)
async def generate_plan_preview(
    body: PlanGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanGeneratePreviewResponse:
    """
    Generate a multi-day study plan preview via LLM.
    
    This endpoint does NOT write to the database. The preview is returned
    for the frontend to review and merge into daily tasks via PUT /api/daily-tasks.
    """
    system_prompt = (
        "你是一名高等数学学习规划助手。根据用户的学习目标、天数和每日时长，"
        "生成一份按日期拆分的学习计划预览。\n\n"
        "请仅返回一个 JSON 对象，不要包含多余文字。\n"
        "JSON 格式为：\n"
        '{\n'
        '  "preview": [\n'
        '    {\n'
        '      "date": "YYYY-MM-DD",\n'
        '      "tasks": [\n'
        '        { "content": "任务描述", "suggested_order": 1 },\n'
        '        { "content": "任务描述", "suggested_order": 2 }\n'
        '      ]\n'
        '    }\n'
        '  ]\n'
        '}\n'
    )

    hours_hint = ""
    if body.daily_hours:
        hours_hint = f"每日可用学习时长约 {body.daily_hours} 小时。"

    overflow_hint = {
        "R1": "如果学习量超出每日时长，请削减次要任务量，不延长天数。",
        "R2": "如果学习量超出每日时长，请自动平摊并在必要时建议延长天数。",
        "R3": "如果学习量超出每日时长，请在任务中标注超出提示，由用户手动调整。",
    }.get(body.overflow_strategy, "")

    review_hint = ""
    if body.include_review:
        review_hint = "请在计划中包含错题复习环节。"

    dates_range = [
        (body.start_date + timedelta(days=i)).isoformat() for i in range(body.days)
    ]

    user_prompt = (
        f"学习目标：{body.goal}\n"
        f"起始日期：{body.start_date.isoformat()}\n"
        f"持续天数：{body.days} 天\n"
        f"日期范围：{dates_range[0]} 至 {dates_range[-1]}\n"
        f"{hours_hint}\n"
        f"{overflow_hint}\n"
        f"{review_hint}\n\n"
        "请按上述 JSON 格式返回计划预览，每个日期一个对象。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        raw = await llm.chat_for_user(
            db=db,
            user=current_user,
            messages=messages,
            stream=False,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LLM 调用失败: {exc}",
        ) from exc

    if not isinstance(raw, str):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected LLM response type",
        )

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM returned non-JSON response",
        ) from exc

    if not isinstance(parsed, dict) or "preview" not in parsed:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM JSON must contain 'preview' array",
        )

    preview_raw = parsed["preview"]
    if not isinstance(preview_raw, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="'preview' must be an array",
        )

    preview: list[GeneratedDayPlan] = []
    for day_obj in preview_raw:
        if not isinstance(day_obj, dict):
            continue
        day_date_str = day_obj.get("date", "")
        day_tasks_raw = day_obj.get("tasks", [])
        if not isinstance(day_tasks_raw, list):
            continue

        try:
            day_date = datetime.strptime(day_date_str, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            continue

        tasks: list[GeneratedTaskItem] = []
        for i, t in enumerate(day_tasks_raw):
            if isinstance(t, dict):
                content = str(t.get("content", "")).strip()
                suggested_order = t.get("suggested_order", i + 1)
                if content:
                    tasks.append(
                        GeneratedTaskItem(content=content, suggested_order=suggested_order)
                    )
            elif isinstance(t, str) and t.strip():
                tasks.append(GeneratedTaskItem(content=t.strip(), suggested_order=i + 1))

        if tasks:
            preview.append(GeneratedDayPlan(date=day_date, tasks=tasks))

    return PlanGeneratePreviewResponse(preview=preview)
