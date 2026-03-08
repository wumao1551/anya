"""Photo search API: upload question image, call LLM vision, store record."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.search import SearchRecord
from app.models.user import User
from app.schemas.search import SearchPhotoResponse
from app.services import glm, llm
from app.utils.image import to_data_uri, save_upload_to_user_dir


router = APIRouter(prefix="/api/search", tags=["search"])


MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5MB


def _uploads_root() -> Path:
    """Root directory for uploaded images under static/uploads."""
    base = Path(__file__).resolve().parent.parent  # app/
    return base / "static" / "uploads"


@router.post("/photo", response_model=SearchPhotoResponse)
async def search_photo(
    file: Annotated[UploadFile, File(..., description="Question image")],
    question_text: Annotated[str | None, Form()] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SearchPhotoResponse:
    """Upload a question image, call GLM Vision via user's provider, and store record."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only image uploads are supported",
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file",
        )
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image too large (max 5MB)",
        )

    # Save under static/uploads/{user_id}/{uuid}.{ext}
    filename_suffix = Path(file.filename or "").suffix or ".jpg"
    safe_name = f"{uuid4().hex}{filename_suffix}"
    root = _uploads_root()
    saved_path = save_upload_to_user_dir(
        root=root,
        user_id=current_user.id,
        filename=safe_name,
        fileobj=BytesIO(data),
    )

    static_dir = root.parent  # .../static
    try:
        relative_path = saved_path.relative_to(static_dir)
    except ValueError:
        # Fallback: store path relative to project root
        relative_path = saved_path.name

    mime = file.content_type or "image/jpeg"
    data_uri = to_data_uri(data, mime_type=mime)

    prompt_parts = [
        "你是一名高等数学助教，请根据题目图片分析解题思路并给出详细步骤，最后明确写出答案。请按以下三个小标题分段输出：**思路**、**步骤**、**答案**。",
    ]
    if question_text:
        prompt_parts.append(f"补充说明：{question_text}")
    prompt = "\n".join(prompt_parts)

    vision_message = glm.build_vision_message(
        prompt,
        image_url=data_uri,
    )
    # Ensure image is present so the vision model receives the question image
    content = vision_message.get("content") or []
    has_image = any(
        p.get("type") == "image_url"
        and isinstance(p.get("image_url"), dict)
        and p["image_url"].get("url")
        for p in content
    )
    if not has_image:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Vision message missing image part",
        )

    # Use user-level provider dispatch (vision capability: vision → general fallback)
    try:
        answer = await llm.chat_for_user(
            db=db,
            user=current_user,
            messages=[vision_message],
            stream=False,
            capability_type="vision",
        )
    except httpx.ReadTimeout:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="请求视觉模型超时，请稍后重试或换用更小图片",
        )
    if not isinstance(answer, str):
        # Defensive: chat_for_user(stream=False) should always return str
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected LLM response type",
        )

    record = SearchRecord(
        user_id=current_user.id,
        image_path=str(relative_path),
        question_text=question_text,
        answer_text=answer,
    )
    db.add(record)
    await db.flush()

    return SearchPhotoResponse(record_id=record.id, answer=answer)

