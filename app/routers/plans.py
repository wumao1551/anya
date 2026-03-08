"""Plans API: CRUD for study plans and AI-generated plans."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.plan import Plan, PlanItem
from app.models.user import User
from app.schemas.plan import PlanItemSchema, PlanSchema
from app.services import llm


router = APIRouter(prefix="/api/plans", tags=["plans"])


@router.get("", response_model=list[PlanSchema])
async def list_plans(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PlanSchema]:
    """List study plans for current user."""
    # 先查出当前用户的所有 Plan
    res = await db.execute(
        select(Plan)
        .where(Plan.user_id == current_user.id)
        .order_by(Plan.id.desc())
    )
    plans = res.scalars().all()
    # 再为每个 Plan 单独查 items，避免在 Pydantic 里触发 lazy load
    plan_schemas: list[PlanSchema] = []
    for p in plans:
        res_items = await db.execute(
            select(PlanItem)
            .where(PlanItem.plan_id == p.id)
            .order_by(PlanItem.id)
        )
        items = res_items.scalars().all()
        plan_schemas.append(
            PlanSchema(
                id=p.id,
                title=p.title,
                is_ai_generated=p.is_ai_generated,
                created_at=p.created_at,
                updated_at=p.updated_at,
                items=[
                    PlanItemSchema.model_validate(i, from_attributes=True)
                    for i in items
                ],
            )
        )
    return plan_schemas


class PlanCreateRequest(PlanSchema.__bases__[0]):  # BaseModel
    title: str
    items: list[str] = []


@router.post("", response_model=PlanSchema)
async def create_plan(
    body: PlanCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanSchema:
    """Create a manual study plan for current user."""
    if not body.title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Title is required",
        )
    plan = Plan(
        user_id=current_user.id,
        title=body.title.strip(),
        is_ai_generated=False,
    )
    db.add(plan)
    await db.flush()

    for content in body.items:
        if not content.strip():
            continue
        item = PlanItem(plan_id=plan.id, content=content.strip(), done=False)
        db.add(item)

    await db.flush()
    await db.refresh(plan)

    # Explicitly query items to avoid lazy loading inside Pydantic
    res_items = await db.execute(
        select(PlanItem)
        .where(PlanItem.plan_id == plan.id)
        .order_by(PlanItem.id)
    )
    items = res_items.scalars().all()

    return PlanSchema(
        id=plan.id,
        title=plan.title,
        is_ai_generated=plan.is_ai_generated,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        items=[PlanItemSchema.model_validate(i, from_attributes=True) for i in items],
    )


@router.get("/{plan_id}/items", response_model=list[PlanItemSchema])
async def list_plan_items(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PlanItemSchema]:
    """List items of a specific plan for current user."""
    res = await db.execute(
        select(Plan).where(
            Plan.id == plan_id,
            Plan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    res2 = await db.execute(
        select(PlanItem)
        .where(PlanItem.plan_id == plan.id)
        .order_by(PlanItem.id)
    )
    items = res2.scalars().all()
    return [PlanItemSchema.model_validate(i, from_attributes=True) for i in items]


class PlanItemCreateRequest(PlanSchema.__bases__[0]):
    content: str


@router.post("/{plan_id}/items", response_model=PlanItemSchema)
async def add_plan_item(
    plan_id: int,
    body: PlanItemCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanItemSchema:
    """Add a new item to a plan."""
    res = await db.execute(
        select(Plan).where(
            Plan.id == plan_id,
            Plan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
    if not body.content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content is required",
        )
    item = PlanItem(plan_id=plan.id, content=body.content.strip(), done=False)
    db.add(item)
    await db.flush()
    return PlanItemSchema.model_validate(item, from_attributes=True)


class PlanItemUpdateRequest(PlanSchema.__bases__[0]):
    item_id: int
    done: bool


@router.patch("/{plan_id}/items", response_model=PlanItemSchema)
async def update_plan_item(
    plan_id: int,
    body: PlanItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanItemSchema:
    """Update a plan item 'done' status for a plan of current user."""
    res = await db.execute(
        select(Plan).where(
            Plan.id == plan_id,
            Plan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    res2 = await db.execute(
        select(PlanItem).where(
            PlanItem.id == body.item_id,
            PlanItem.plan_id == plan.id,
        )
    )
    item = res2.scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan item not found",
        )

    item.done = body.done
    if body.done and item.completed_at is None:
        from datetime import datetime

        item.completed_at = datetime.utcnow()
    if not body.done:
        item.completed_at = None

    db.add(item)
    await db.flush()
    return PlanItemSchema.model_validate(item, from_attributes=True)


class PlanGenerateRequest(PlanSchema.__bases__[0]):
    description: str


@router.post("/generate", response_model=PlanSchema)
async def generate_plan(
    body: PlanGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanSchema:
    """Generate a study plan via LLM and persist it."""
    if not body.description.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Description is required",
        )

    system_prompt = (
        "你是一名高等数学学习规划助手，根据用户的学习目标生成一个高效的学习计划。"
        "请仅返回一个 JSON 对象，不要包含多余文字。"
        'JSON 格式为：{"title": "...", "items": ["任务1", "任务2", ...]}。'
    )
    user_prompt = (
        "用户的学习目标与约束如下：\n"
        f"{body.description}\n\n"
        "请按照上述 JSON 格式返回计划，仅返回 JSON。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    raw = await llm.chat_for_user(
        db=db,
        user=current_user,
        messages=messages,
        stream=False,
        capability_type="text",
    )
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

    if not isinstance(parsed, dict) or "title" not in parsed or "items" not in parsed:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM JSON response must contain title and items",
        )

    title = str(parsed["title"]).strip()
    if not title:
        title = "学习计划"
    raw_items = parsed["items"]
    if not isinstance(raw_items, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM items field must be a list",
        )

    plan = Plan(
        user_id=current_user.id,
        title=title,
        is_ai_generated=True,
    )
    db.add(plan)
    await db.flush()

    for entry in raw_items:
        content = str(entry).strip()
        if not content:
            continue
        item = PlanItem(plan_id=plan.id, content=content, done=False)
        db.add(item)

    await db.flush()
    await db.refresh(plan)

    # Explicitly query items to avoid lazy loading inside Pydantic
    res_items = await db.execute(
        select(PlanItem)
        .where(PlanItem.plan_id == plan.id)
        .order_by(PlanItem.id)
    )
    items = res_items.scalars().all()

    return PlanSchema(
        id=plan.id,
        title=plan.title,
        is_ai_generated=plan.is_ai_generated,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        items=[PlanItemSchema.model_validate(i, from_attributes=True) for i in items],
    )

