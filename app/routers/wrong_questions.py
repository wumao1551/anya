"""Wrong questions API: add from search/homework, list and delete (per user)."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.homework import HomeworkRecord
from app.models.search import SearchRecord
from app.models.user import User
from app.models.wrong_question import WrongQuestion
from app.schemas.wrong_question import (
    WrongQuestionCreate,
    WrongQuestionResponse,
    WrongQuestionUpdate,
)

router = APIRouter(prefix="/api/wrong-questions", tags=["wrong-questions"])

MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2MB


@router.get("", response_model=list[WrongQuestionResponse])
async def list_wrong_questions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    order: Annotated[str, Query(description="asc or desc")] = "desc",
) -> list[WrongQuestionResponse]:
    """List wrong questions for current user. order=asc | desc by created_at."""
    order_asc = (order or "desc").strip().lower() == "asc"
    result = await db.execute(
        select(WrongQuestion)
        .where(WrongQuestion.user_id == current_user.id)
        .order_by(
            WrongQuestion.created_at.asc() if order_asc else WrongQuestion.created_at.desc()
        )
    )
    rows = result.scalars().all()

    items: list[WrongQuestionResponse] = []
    for row in rows:
        detail_obj = json.loads(row.detail_json) if row.detail_json else None
        items.append(
            WrongQuestionResponse(
                id=row.id,
                source=row.source,
                source_id=row.source_id,
                question_summary=row.question_summary,
                detail_json=detail_obj,
                reviewed=row.reviewed,
                notes=row.notes,
                created_at=getattr(row, "created_at", None),
                answer_text=row.answer_text,
                question_text=row.question_text,
                has_image=row.image_data is not None,
            )
        )
    return items


async def _ensure_source_record_belongs_to_user(
    db: AsyncSession,
    user_id: int,
    source: str,
    source_id: int,
) -> None:
    if source == "search":
        result = await db.execute(
            select(SearchRecord).where(
                SearchRecord.id == source_id,
                SearchRecord.user_id == user_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Search record not found for current user",
            )
    elif source == "homework":
        if source_id == 0:
            return
        result = await db.execute(
            select(HomeworkRecord).where(
                HomeworkRecord.id == source_id,
                HomeworkRecord.user_id == user_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Homework record not found for current user",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported source",
        )


def _build_response_from_row(row: WrongQuestion, detail_obj: dict | None) -> WrongQuestionResponse:
    return WrongQuestionResponse(
        id=row.id,
        source=row.source,
        source_id=row.source_id,
        question_summary=row.question_summary,
        detail_json=detail_obj,
        reviewed=row.reviewed,
        notes=row.notes,
        created_at=getattr(row, "created_at", None),
        answer_text=row.answer_text,
        question_text=row.question_text,
        has_image=row.image_data is not None,
    )


@router.post("", response_model=WrongQuestionResponse)
async def add_wrong_question(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WrongQuestionResponse:
    """Add a wrong question. Accepts application/json or multipart/form-data (with optional file)."""
    content_type = request.headers.get("content-type") or ""

    if "application/json" in content_type:
        body = await request.json()
        create = WrongQuestionCreate(**body)
        await _ensure_source_record_belongs_to_user(
            db=db,
            user_id=current_user.id,
            source=create.source,
            source_id=create.source_id,
        )
        detail_str = (
            json.dumps(create.detail_json, ensure_ascii=False) if create.detail_json else None
        )
        row = WrongQuestion(
            user_id=current_user.id,
            source=create.source,
            source_id=create.source_id,
            question_summary=create.question_summary,
            detail_json=detail_str,
            reviewed=False,
            notes=None,
            answer_text=create.answer_text,
            question_text=create.question_text,
            image_data=None,
            image_content_type=None,
        )
        db.add(row)
        await db.flush()
        return _build_response_from_row(row, create.detail_json)

    # multipart/form-data
    form = await request.form()
    source = form.get("source")
    source_id_raw = form.get("source_id")
    question_summary = form.get("question_summary")
    if source is None or source_id_raw is None or question_summary is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="source, source_id, question_summary are required",
        )
    try:
        source_id = int(source_id_raw)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="source_id must be an integer",
        )
    if source not in ("search", "homework"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported source",
        )

    await _ensure_source_record_belongs_to_user(
        db=db,
        user_id=current_user.id,
        source=source,
        source_id=source_id,
    )

    answer_text = form.get("answer_text") or None
    if answer_text is not None and isinstance(answer_text, bytes):
        answer_text = answer_text.decode("utf-8")
    question_text = form.get("question_text") or None
    if question_text is not None and isinstance(question_text, bytes):
        question_text = question_text.decode("utf-8")
    detail_json_raw = form.get("detail_json")
    detail_obj = None
    if detail_json_raw:
        try:
            detail_obj = json.loads(detail_json_raw) if isinstance(detail_json_raw, str) else detail_json_raw
        except (json.JSONDecodeError, TypeError):
            pass
    detail_str = json.dumps(detail_obj, ensure_ascii=False) if detail_obj else None

    image_data: bytes | None = None
    image_content_type: str | None = None
    file_part = form.get("file")
    if file_part is not None and hasattr(file_part, "read"):
        upload = file_part
        if not upload.content_type or not upload.content_type.startswith("image/"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="file must be image/*",
            )
        data = await upload.read()
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image must be ≤2MB",
            )
        image_data = data
        image_content_type = upload.content_type or "image/jpeg"

    row = WrongQuestion(
        user_id=current_user.id,
        source=source,
        source_id=source_id,
        question_summary=question_summary,
        detail_json=detail_str,
        reviewed=False,
        notes=None,
        answer_text=answer_text,
        question_text=question_text,
        image_data=image_data,
        image_content_type=image_content_type,
    )
    db.add(row)
    await db.flush()
    return _build_response_from_row(row, detail_obj)


@router.get("/{wrong_id}/image")
async def get_wrong_question_image(
    wrong_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Return image binary for wrong question; 404 if no image or not owner."""
    result = await db.execute(
        select(WrongQuestion).where(
            WrongQuestion.id == wrong_id,
            WrongQuestion.user_id == current_user.id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None or row.image_data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found or no image",
        )
    return Response(
        content=row.image_data,
        media_type=row.image_content_type or "image/jpeg",
    )


@router.put("/{wrong_id}", response_model=WrongQuestionResponse)
async def update_wrong_question(
    wrong_id: int,
    body: WrongQuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WrongQuestionResponse:
    """Update reviewed and/or notes for a wrong question."""
    result = await db.execute(
        select(WrongQuestion).where(
            WrongQuestion.id == wrong_id,
            WrongQuestion.user_id == current_user.id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wrong question not found",
        )
    if body.reviewed is not None:
        row.reviewed = body.reviewed
    if body.notes is not None:
        row.notes = body.notes

    detail_obj = json.loads(row.detail_json) if row.detail_json else None
    return _build_response_from_row(row, detail_obj)


@router.delete("/{wrong_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wrong_question(
    wrong_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a wrong question belonging to current user."""
    result = await db.execute(
        select(WrongQuestion).where(
            WrongQuestion.id == wrong_id,
            WrongQuestion.user_id == current_user.id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wrong question not found",
        )
    await db.delete(row)

