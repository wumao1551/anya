"""Checkins API: read-only stats based on daily_tasks completion status."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.checkin import Checkin
from app.models.daily_task import DailyTask
from app.models.user import User


router = APIRouter(prefix="/api/checkins", tags=["checkins"])


class DayCheckinStatus(BaseModel):
    """Check-in status for a single day."""

    date: date
    checked: bool


class CheckinStats(BaseModel):
    """Aggregated check-in statistics."""

    current_streak: int
    longest_streak: int
    last_7_days_checked: int
    total_checked_days: int


class CheckinStatsResponse(BaseModel):
    """Response for GET /api/checkins/stats."""

    month: str
    days: list[DayCheckinStatus]
    stats: CheckinStats


def _parse_month(month_str: str | None) -> tuple[int, int]:
    """Parse YYYY-MM format string, return (year, month)."""
    if not month_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="月份参数格式错误",
            headers={"X-Error-Code": "INVALID_MONTH"},
        )
    try:
        parts = month_str.split("-")
        if len(parts) != 2:
            raise ValueError("Invalid format")
        year = int(parts[0])
        month = int(parts[1])
        if month < 1 or month > 12:
            raise ValueError("Month out of range")
        return year, month
    except (ValueError, IndexError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="月份参数格式错误",
            headers={"X-Error-Code": "INVALID_MONTH"},
        ) from exc


async def _compute_day_checked_from_tasks(
    db: AsyncSession, user_id: int, target_date: date
) -> tuple[bool, int, int]:
    """
    Compute check-in status for a date based on daily_tasks.
    
    Returns (checked, total_tasks, completed_tasks).
    - If no tasks exist for that day: checked=False
    - If tasks exist and ALL are done: checked=True
    - Otherwise: checked=False
    """
    result = await db.execute(
        select(DailyTask).where(
            DailyTask.user_id == user_id, DailyTask.date == target_date
        )
    )
    tasks = result.scalars().all()

    total = len(tasks)
    completed = sum(1 for t in tasks if t.done)

    if total == 0:
        return False, 0, 0

    checked = completed == total
    return checked, total, completed


async def _get_or_create_checkin_for_past_date(
    db: AsyncSession, user_id: int, target_date: date
) -> Checkin:
    """
    Get existing checkin record or lazily create one for a past date.
    
    This implements the "lazy update" strategy: if a past date's checkin
    record is missing, compute it from daily_tasks and persist it.
    """
    result = await db.execute(
        select(Checkin).where(
            Checkin.user_id == user_id, Checkin.date == target_date
        )
    )
    existing = result.scalar_one_or_none()

    if existing is not None:
        return existing

    checked, total, completed = await _compute_day_checked_from_tasks(
        db, user_id, target_date
    )

    new_checkin = Checkin(
        user_id=user_id,
        date=target_date,
        checked=checked,
        total_tasks=total,
        completed_tasks=completed,
    )
    db.add(new_checkin)
    await db.flush()
    return new_checkin


async def _get_day_checked_status(
    db: AsyncSession, user_id: int, target_date: date, today: date
) -> bool:
    """
    Get check-in status for a specific date.
    
    - Future dates: always False
    - Today: compute in real-time from daily_tasks (don't persist)
    - Past dates: read from checkins table or lazy-create
    """
    if target_date > today:
        return False

    if target_date == today:
        checked, _, _ = await _compute_day_checked_from_tasks(db, user_id, target_date)
        return checked

    checkin = await _get_or_create_checkin_for_past_date(db, user_id, target_date)
    return checkin.checked


async def _compute_stats(
    db: AsyncSession, user_id: int, today: date
) -> CheckinStats:
    """Compute all check-in statistics for a user."""
    current_streak = await _compute_current_streak(db, user_id, today)
    longest_streak = await _compute_longest_streak(db, user_id, today)
    last_7 = await _compute_last_7_days(db, user_id, today)
    total = await _compute_total_checked(db, user_id, today)

    return CheckinStats(
        current_streak=current_streak,
        longest_streak=longest_streak,
        last_7_days_checked=last_7,
        total_checked_days=total,
    )


async def _compute_current_streak(
    db: AsyncSession, user_id: int, today: date
) -> int:
    """Compute current consecutive check-in streak from today backwards."""
    streak = 0
    current_date = today

    while True:
        checked = await _get_day_checked_status(db, user_id, current_date, today)
        if not checked:
            break
        streak += 1
        current_date -= timedelta(days=1)
        if streak > 365 * 10:
            break

    return streak


async def _compute_longest_streak(
    db: AsyncSession, user_id: int, today: date
) -> int:
    """Compute the longest consecutive check-in streak in history."""
    result = await db.execute(
        select(Checkin)
        .where(Checkin.user_id == user_id, Checkin.checked == True)
        .order_by(Checkin.date)
    )
    checked_dates = [c.date for c in result.scalars().all()]

    today_checked, _, _ = await _compute_day_checked_from_tasks(db, user_id, today)
    if today_checked and today not in checked_dates:
        checked_dates.append(today)
        checked_dates.sort()

    if not checked_dates:
        return 0

    longest = 1
    current = 1

    for i in range(1, len(checked_dates)):
        if checked_dates[i] - checked_dates[i - 1] == timedelta(days=1):
            current += 1
            longest = max(longest, current)
        else:
            current = 1

    return longest


async def _compute_last_7_days(
    db: AsyncSession, user_id: int, today: date
) -> int:
    """Compute number of checked days in the last 7 days (including today)."""
    count = 0
    for i in range(7):
        d = today - timedelta(days=i)
        checked = await _get_day_checked_status(db, user_id, d, today)
        if checked:
            count += 1
    return count


async def _compute_total_checked(
    db: AsyncSession, user_id: int, today: date
) -> int:
    """Compute total number of checked days."""
    result = await db.execute(
        select(func.count())
        .select_from(Checkin)
        .where(Checkin.user_id == user_id, Checkin.checked == True)
    )
    db_count = result.scalar() or 0

    today_checked, _, _ = await _compute_day_checked_from_tasks(db, user_id, today)

    existing_today = await db.execute(
        select(Checkin).where(
            Checkin.user_id == user_id,
            Checkin.date == today,
            Checkin.checked == True,
        )
    )
    today_already_counted = existing_today.scalar_one_or_none() is not None

    if today_checked and not today_already_counted:
        return db_count + 1

    return db_count


@router.get("/stats", response_model=CheckinStatsResponse)
async def get_checkin_stats(
    month: str = Query(..., description="月份 YYYY-MM"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CheckinStatsResponse:
    """
    Get check-in statistics and daily status for a specific month.
    
    Returns the check-in status for each day in the month, plus aggregated
    statistics (current streak, longest streak, last 7 days, total).
    """
    year, month_num = _parse_month(month)
    today = date.today()

    _, last_day = calendar.monthrange(year, month_num)
    month_start = date(year, month_num, 1)
    month_end = date(year, month_num, last_day)

    days: list[DayCheckinStatus] = []

    current_date = month_start
    while current_date <= month_end:
        checked = await _get_day_checked_status(db, current_user.id, current_date, today)
        days.append(DayCheckinStatus(date=current_date, checked=checked))
        current_date += timedelta(days=1)

    stats = await _compute_stats(db, current_user.id, today)

    return CheckinStatsResponse(
        month=month,
        days=days,
        stats=stats,
    )
