"""DailyTask model: per-user daily learning tasks."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class DailyTask(Base, TimestampMixin):
    """
    Daily task for a user on a specific date.

    Each user can have multiple tasks per day, ordered by order_index.
    This replaces the external-facing "Plan" concept with a simpler
    "daily tasks" abstraction.
    """

    __tablename__ = "daily_tasks"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    __table_args__ = (
        Index("ix_daily_tasks_user_date_order", "user_id", "date", "order_index"),
    )
