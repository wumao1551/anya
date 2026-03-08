"""WrongQuestion model: user's collection of incorrect questions."""

from sqlalchemy import Boolean, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class WrongQuestion(Base, TimestampMixin):
    __tablename__ = "wrong_questions"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    # "search" or "homework"
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    # ID of the source record (search_records.id or homework_records.id)
    source_id: Mapped[int] = mapped_column(Integer, nullable=False)
    question_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    # Optional JSON string with more details
    detail_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Whether the user has reviewed this question (default False)
    reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # User notes (optional)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Snapshot: AI 解析/评语全文
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Snapshot: 题目/题干全文
    question_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Snapshot: 题目图片二进制，单张 ≤2MB
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    # 图片 Content-Type，如 image/jpeg
    image_content_type: Mapped[str | None] = mapped_column(String(64), nullable=True)

