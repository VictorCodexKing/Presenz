"""Admin overview computations — read from the consolidated daily_attendance table.

One row per employee per day already holds time_in / time_out / status, so the overview is a
straight read + aggregate (no event replaying). Employees with no row today are Absent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DailyAttendance, User


@dataclass
class EmployeeDay:
    user_id: str
    name: str
    in_time: str | None
    out_time: str | None
    status: str  # "Present" | "Late" | "Absent"


@dataclass
class Overview:
    employees: int = 0
    on_time: int = 0
    late: int = 0
    absent: int = 0
    rows: list[EmployeeDay] = field(default_factory=list)


def _tz() -> timezone:
    return timezone(timedelta(hours=settings.timezone_offset_hours))


def _hhmm(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(_tz()).strftime("%H:%M")


def compute_overview(db: Session, *, on: date | None = None) -> Overview:
    tz = _tz()
    today = on or datetime.now(tz).date()

    employees = (
        db.query(User)
        .filter(User.role == "employee", User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )

    daily = {
        d.user_id: d
        for d in db.query(DailyAttendance).filter(DailyAttendance.work_date == today).all()
    }

    ov = Overview(employees=len(employees))
    for emp in employees:
        name = emp.full_name or emp.username or emp.email
        row = daily.get(emp.id)
        if row is None or row.time_in is None:
            ov.absent += 1
            ov.rows.append(EmployeeDay(str(emp.id), name, None, None, "Absent"))
            continue
        if row.status == "Late":
            ov.late += 1
        else:
            ov.on_time += 1
        ov.rows.append(
            EmployeeDay(
                user_id=str(emp.id),
                name=name,
                in_time=_hhmm(row.time_in),
                out_time=_hhmm(row.time_out),
                status=row.status,
            )
        )
    return ov
