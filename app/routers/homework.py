"""Homework grading API: send homework content to LLM, return structured results (pure computation, no mandatory persistence per 2026-03-06)."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.homework import (
    HomeworkGradeRequest,
    HomeworkGradeResponse,
    QuestionResult,
)
from app.services import llm
from app.utils.image import to_data_uri


router = APIRouter(prefix="/api/homework", tags=["homework"])

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10MB per image
MAX_IMAGES = 5


@router.post("/grade", response_model=HomeworkGradeResponse)
async def grade_homework(
    body: HomeworkGradeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HomeworkGradeResponse:
    """Grade homework content using user's configured LLM provider."""
    if body.content_type != "text":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only text homework is supported currently",
        )
    if not body.content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Homework content is empty",
        )

    # Build prompt: return JSON with question_index/correct/comment/question_text (all four required)
    system_prompt = (
        "你是一名严谨的高等数学老师，需要批改学生的作业。\n"
        "对每一道题你需要做三件事：1) 判断对错 correct；2) 写简短中文评语 comment；"
        "3) 从内容中截取或概括该题的题干，填入 question_text（必填，不可留空）。\n"
        "最终仅返回一个 JSON 数组，不要任何解释。数组中每个元素必须包含四个字段："
        "question_index(从1开始的整数)、correct(布尔)、comment(字符串)、question_text(该题题干摘要，字符串，不能为空)。\n"
        "输出格式示例："
        '[{"question_index":1,"correct":true,"comment":"答对了","question_text":"求函数f(x)=x^2的导数"},{"question_index":2,"correct":false,"comment":"有误","question_text":"计算定积分∫0^1 x dx"}]'
    )
    user_prompt = (
        "下面是学生的作业内容（题目与作答）：\n"
        f"{body.content}\n\n"
        "请按上述格式返回 JSON 数组，每条必须包含 question_text（该题题干摘要），仅返回 JSON。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    raw_answer = await llm.chat_for_user(
        db=db,
        user=current_user,
        messages=messages,
        stream=False,
        capability_type="text",
    )
    if not isinstance(raw_answer, str):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected LLM response type",
        )

    try:
        parsed = json.loads(raw_answer)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM returned non-JSON response",
        ) from exc

    if not isinstance(parsed, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM JSON response must be a list",
        )

    try:
        results = [
            QuestionResult(
                question_index=item["question_index"],
                correct=item["correct"],
                comment=item.get("comment", ""),
                question_text=item.get("question_text", ""),
            )
            for item in parsed
        ]
    except (KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid question result format from LLM",
        ) from exc

    # Pure computation per 2026-03-06: no mandatory write to homework_records; frontend shows this result only; add-to-wrong-set uses source="homework" without record_id.
    return HomeworkGradeResponse(record_id=None, results=results)


@router.post("/grade/images", response_model=HomeworkGradeResponse)
async def grade_homework_images(
    files: Annotated[list[UploadFile], File(..., description="Up to 5 homework images")],
    instruction: Annotated[str | None, Form()] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HomeworkGradeResponse:
    """Grade homework from uploaded images (vision); pure computation, no persistence."""
    if len(files) > MAX_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At most {MAX_IMAGES} images allowed",
        )
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one image is required",
        )

    parts: list[dict] = []
    prompt_parts = [
        "你是一名严谨的高等数学老师，需要批改学生的作业图片。\n"
        "对每一道题你需要做三件事：1) 判断对错 correct；2) 写简短中文评语 comment；"
        "3) 从图片中识别或概括该题的题干，填入 question_text（必填，不可留空）。\n"
        "最终仅返回一个 JSON 数组，不要任何解释。数组中每个元素必须包含四个字段："
        "question_index(从1开始的整数)、correct(布尔)、comment(字符串)、question_text(该题题干摘要，从图片中识别，字符串，不能为空)。\n"
        "输出格式示例："
        '[{"question_index":1,"correct":true,"comment":"正确","question_text":"第1题题干摘要"},{"question_index":2,"correct":false,"comment":"需订正","question_text":"第2题题干摘要"}]'
    ]
    if instruction and instruction.strip():
        prompt_parts.append(f"\n补充说明：{instruction.strip()}")
    prompt_parts.append("\n请按上述格式返回 JSON 数组，每条必须包含 question_text（从图片中识别的该题题干），仅返回 JSON。")
    text_content = "\n".join(prompt_parts)
    parts.append({"type": "text", "text": text_content})

    for f in files:
        if not f.content_type or not f.content_type.startswith("image/"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only image uploads are supported",
            )
        data = await f.read()
        if not data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty file",
            )
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Image too large (max 10MB each)",
            )
        mime = f.content_type or "image/jpeg"
        data_uri = to_data_uri(data, mime_type=mime)
        parts.append({"type": "image_url", "image_url": {"url": data_uri}})

    vision_message = {"role": "user", "content": parts}
    raw_answer = await llm.chat_for_user(
        db=db,
        user=current_user,
        messages=[vision_message],
        stream=False,
        capability_type="vision",
    )
    if not isinstance(raw_answer, str):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected LLM response type",
        )

    try:
        parsed = json.loads(raw_answer)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM returned non-JSON response",
        ) from exc

    if not isinstance(parsed, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM JSON response must be a list",
        )

    try:
        results = [
            QuestionResult(
                question_index=item["question_index"],
                correct=item["correct"],
                comment=item.get("comment", ""),
                question_text=item.get("question_text", ""),
            )
            for item in parsed
        ]
    except (KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid question result format from LLM",
        ) from exc

    return HomeworkGradeResponse(record_id=None, results=results)

