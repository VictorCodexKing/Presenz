"""Leave + holiday logic and day classification.

`classify_day` is the single source of truth for "what kind of day is this" for a given
employee, combining weekends (Mon-Fri company), public holidays, approved leave, and actual
attendance. Used by the calendar and to make "Absent" honest (a holiday / approved-leave /
weekend day is never counted as Absent).

Day classification precedence (highest first):
  Holiday > Approved Leave > Weekend > Present/Late (clocked in) > Absent (a past workday
  with no record) > Upcoming (a future workday, not yet due).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DailyAttendance, Holiday, LeaveRequest, User


def _tz() -> timezone:
    return timezone(timedelta(hours=settings.timezone_offset_hours))


def today_local() -> date:
    return datetime.now(_tz()).date()


def is_weekend(d: date) -> bool:
    # Monday=0 .. Sunday=6; company works Mon-Fri.
    return d.weekday() >= 5


@dataclass
class DayInfo:
    day: str            # ISO date
    kind: str           # Holiday | Leave | Weekend | Present | Late | Absent | Upcoming
    label: str | None   # holiday name / leave type / in-out summary
    check_in: str | None = None
    check_out: str | None = None


def _holidays_in_range(db: Session, start: date, end: date) -> dict[date, str]:
    rows = (
        db.query(Holiday)
        .filter(Holiday.holiday_date >= start, Holiday.holiday_date <= end)
        .all()
    )
    return {h.holiday_date: h.name for h in rows}


def _approved_leave_in_range(db: Session, user_id, start: date, end: date) -> dict[date, str]:
    """Map each approved-leave date in range -> leave_type."""
    rows = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.user_id == user_id,
            LeaveRequest.status == "approved",
            LeaveRequest.start_date <= end,
            LeaveRequest.end_date >= start,
        )
        .all()
    )
    out: dict[date, str] = {}
    for r in rows:
        d = max(r.start_date, start)
        last = min(r.end_date, end)
        while d <= last:
            out[d] = r.leave_type
            d += timedelta(days=1)
    return out


def _hhmm(dt, tz) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).strftime("%H:%M")


def classify_range(db: Session, user: User, start: date, end: date) -> list[DayInfo]:
    tz = _tz()
    today = today_local()
    holidays = _holidays_in_range(db, start, end)
    leave = _approved_leave_in_range(db, user.id, start, end)
    daily = {
        d.work_date: d
        for d in db.query(DailyAttendance)
        .filter(
            DailyAttendance.user_id == user.id,
            DailyAttendance.work_date >= start,
            DailyAttendance.work_date <= end,
        )
        .all()
    }

    result: list[DayInfo] = []
    d = start
    while d <= end:
        iso = d.isoformat()
        rec = daily.get(d)

        if d in holidays:
            result.append(DayInfo(iso, "Holiday", holidays[d]))
        elif d in leave:
            result.append(DayInfo(iso, "Leave", leave[d].capitalize()))
        elif rec is not None and rec.time_in is not None:
            # Actual attendance takes precedence even on weekends (weekend work counts).
            result.append(
                DayInfo(
                    iso, rec.status, None,
                    check_in=_hhmm(rec.time_in, tz),
                    check_out=_hhmm(rec.time_out, tz),
                )
            )
        elif is_weekend(d):
            result.append(DayInfo(iso, "Weekend", None))
        elif d > today:
            result.append(DayInfo(iso, "Upcoming", None))
        else:
            # Past Mon-Fri workday, no attendance, not holiday/leave -> Absent.
            result.append(DayInfo(iso, "Absent", None))
        d += timedelta(days=1)

    return result


def count_leave_days_excluding_nonworking(db: Session, start: date, end: date) -> int:
    """Number of Mon-Fri, non-holiday days in [start, end] (for leave accounting)."""
    holidays = set(_holidays_in_range(db, start, end).keys())
    n = 0
    d = start
    while d <= end:
        if not is_weekend(d) and d not in holidays:
            n += 1
        d += timedelta(days=1)
    return n
