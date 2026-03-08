"""HomeworkRecord model: graded homework history."""

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class HomeworkRecord(Base, TimestampMixin):
    __tablename__ = "homework_records"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    # "text" or "image" etc.
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    # For text-based homework content.
    content_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # For image-based homework content (e.g. path under static/uploads).
    content_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # JSON string storing per-question results: [{question_index, correct, comment}, ...]
    result_json: Mapped[str] = mapped_column(Text, nullable=False)

