"""Admin overview computations.

Turns raw ARRIVAL/DEPARTURE events into the daily summary the admin console shows:
per-employee In/Out + status (Present / Late / Absent), plus the headline counts.

Rules (configurable via settings):
  - Timezone: stored timestamps (UTC) are converted to UTC+offset (default +8, Malaysia).
  - "Today" is the current date in that local timezone.
  - In  = earliest ARRIVAL today; Out = latest DEPARTURE today (local time strings "HH:MM").
  - Status:
      * Absent  — no ARRIVAL today.
      * Late    — first ARRIVAL is after work_start (default 09:00 local).
      * Present — first ARRIVAL at or before work_start (shown as "on time").
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AttendanceRecord, User


@dataclass
class EmployeeDay:
    user_id: str
    name: str
    in_time: str | None   # "HH:MM" local, or None
    out_time: str | None  # "HH:MM" local, or None
    status: str           # "Present" | "Late" | "Absent"


@dataclass
class Overview:
    employees: int = 0
    on_time: int = 0
    late: int = 0
    absent: int = 0
    rows: list[EmployeeDay] = field(default_factory=list)


def _local_tz() -> timezone:
    return timezone(timedelta(hours=settings.timezone_offset_hours))


def _to_local(dt: datetime, tz: timezone) -> datetime:
    # Stored values are UTC (tz-aware); naive values are assumed UTC.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz)


def compute_overview(db: Session, *, on: date | None = None) -> Overview:
    tz = _local_tz()
    today_local = on or datetime.now(tz).date()

    # Local-day window [00:00, 24:00) converted to UTC for the query.
    day_start_local = datetime.combine(today_local, time.min, tzinfo=tz)
    day_end_local = day_start_local + timedelta(days=1)
    start_utc = day_start_local.astimezone(timezone.utc)
    end_utc = day_end_local.astimezone(timezone.utc)

    work_start = time(settings.work_start_hour, settings.work_start_minute)

    employees = (
        db.query(User)
        .filter(User.role == "employee", User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.event_timestamp >= start_utc,
            AttendanceRecord.event_timestamp < end_utc,
        )
        .all()
    )

    # Group today's events by user.
    arrivals: dict[str, list[datetime]] = {}
    departures: dict[str, list[datetime]] = {}
    for r in records:
        uid = str(r.user_id)
        local_dt = _to_local(r.event_timestamp, tz)
        if r.event_type == "ARRIVAL":
            arrivals.setdefault(uid, []).append(local_dt)
        elif r.event_type == "DEPARTURE":
            departures.setdefault(uid, []).append(local_dt)

    ov = Overview(employees=len(employees))

    for emp in employees:
        uid = str(emp.id)
        name = emp.full_name or emp.username or emp.email
        emp_arrivals = sorted(arrivals.get(uid, []))
        emp_departures = sorted(departures.get(uid, []))

        if not emp_arrivals:
            ov.absent += 1
            ov.rows.append(EmployeeDay(uid, name, None, None, "Absent"))
            continue

        first_in = emp_arrivals[0]
        last_out = emp_departures[-1] if emp_departures else None

        if first_in.time() > work_start:
            status = "Late"
            ov.late += 1
        else:
            status = "Present"
            ov.on_time += 1

        ov.rows.append(
            EmployeeDay(
                user_id=uid,
                name=name,
                in_time=first_in.strftime("%H:%M"),
                out_time=last_out.strftime("%H:%M") if last_out else None,
                status=status,
            )
        )

    return ov
