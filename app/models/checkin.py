"""Checkin model: historical snapshot of daily check-in status derived from daily_tasks."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Checkin(Base, TimestampMixin):
    """
    Daily check-in snapshot for a user.
    
    This is NOT a user-created record. It's a historical snapshot that the system
    writes based on daily_tasks completion status. For past dates, the checked
    status is fixed. For today, the status is computed in real-time from daily_tasks.
    """

    __tablename__ = "checkins"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    total_tasks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_tasks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_checkins_user_date"),
    )
