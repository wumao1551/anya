"""SearchRecord model: photo-based question search history."""

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class SearchRecord(Base, TimestampMixin):
    __tablename__ = "search_records"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    # Relative path under static/, e.g. "uploads/{user_id}/{filename}"
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    question_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)

