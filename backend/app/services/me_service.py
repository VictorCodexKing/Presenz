"""Employee self-service: daily-summary check-in/out + personal reporting.

Design (industry-standard "one row per person per day" + derived status):
  - Check-in / check-out UPSERT a single `daily_attendance` row per (user, local date).
    Repeated taps only update that one row, so spamming can never create extra rows.
  - time_in keeps the EARLIEST arrival; time_out keeps the LATEST departure (payroll norm,
    so a later re-tap cannot hide lateness).
  - status is DERIVED on every write: Absent (no time_in) / Late (time_in after work start)
    / Present (time_in at or before work start).
  - A detailed `attendance_records` row is still written per tap as the audit trail (GPS,
    and — on the mobile path — the selfie). The daily table is what the UI reads.

All day/time logic uses the configured local timezone (UTC+8 by default).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AttendanceRecord, DailyAttendance, User


def _tz() -> timezone:
    return timezone(timedelta(hours=settings.timezone_offset_hours))


def _to_local(dt: datetime, tz: timezone) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz)


def _work_start() -> time:
    return time(settings.work_start_hour, settings.work_start_minute)


def _as_utc(dt: datetime | None) -> datetime | None:
    """Normalize a DB-read timestamp to UTC-aware.

    Postgres (timezone=True) returns aware datetimes; SQLite returns naive ones. We store
    UTC, so treat any naive value as UTC to keep comparisons safe across both backends.
    """
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def derive_status(time_in_utc: datetime | None) -> str:
    """Present / Late / Absent from the day's first arrival."""
    if time_in_utc is None:
        return "Absent"
    local_in = _to_local(time_in_utc, _tz())
    return "Late" if local_in.time() > _work_start() else "Present"


@dataclass
class TodayStatus:
    status: str                 # "Present" | "Late" | "Absent"
    checked_in: bool            # currently clocked in (in set, no out after it)
    check_in: str | None        # "HH:MM" local
    check_out: str | None       # "HH:MM" local
    worked_minutes: int
    office_name: str | None


@dataclass
class MonthSummary:
    month: str
    present_days: int
    late_days: int
    absent_days: int
    worked_days: int
    leave_days: int = 0


def _today_local() -> date:
    return datetime.now(_tz()).date()


def _get_or_create_daily(db: Session, user: User, work_date: date) -> DailyAttendance:
    row = (
        db.query(DailyAttendance)
        .filter(DailyAttendance.user_id == user.id, DailyAttendance.work_date == work_date)
        .one_or_none()
    )
    if row is None:
        row = DailyAttendance(user_id=user.id, work_date=work_date, status="Absent")
        db.add(row)
    return row


def _write_audit_event(db, user, event_type, when_utc, latitude, longitude, accuracy):
    """Append to the detailed audit trail (never updated in place)."""
    db.add(
        AttendanceRecord(
            client_event_id=uuid.uuid4(),
            user_id=user.id,
            event_type=event_type,
            event_timestamp=when_utc,
            gps_latitude=latitude,
            gps_longitude=longitude,
            accuracy=accuracy,
            image_object_key=None,
            server_distance_m=None,
        )
    )


def today_status(db: Session, user: User) -> TodayStatus:
    tz = _tz()
    row = (
        db.query(DailyAttendance)
        .filter(DailyAttendance.user_id == user.id, DailyAttendance.work_date == _today_local())
        .one_or_none()
    )
    if row is None:
        return TodayStatus("Absent", False, None, None, 0, user.office.name if user.office else None)

    t_in = _as_utc(row.time_in)
    t_out = _as_utc(row.time_out)

    worked = 0
    if t_in and t_out and t_out > t_in:
        worked = int((t_out - t_in).total_seconds() // 60)

    # "Currently clocked in" = has an in, and no out after that in.
    checked_in = bool(t_in and (t_out is None or t_out < t_in))

    return TodayStatus(
        status=row.status,
        checked_in=checked_in,
        check_in=_to_local(t_in, tz).strftime("%H:%M") if t_in else None,
        check_out=_to_local(t_out, tz).strftime("%H:%M") if t_out else None,
        worked_minutes=worked,
        office_name=user.office.name if user.office else None,
    )


def check_in(db: Session, user: User, *, latitude=None, longitude=None, accuracy=None) -> DailyAttendance:
    now = datetime.now(timezone.utc)
    row = _get_or_create_daily(db, user, _today_local())
    existing_in = _as_utc(row.time_in)
    # Earliest arrival wins (so a later re-tap can't hide lateness).
    if existing_in is None or now < existing_in:
        row.time_in = now
    # Re-checking in means you are back at work: clear any earlier checkout so the day
    # reads as "clocked in" again. (One-row daily model: last state wins for presence.)
    row.time_out = None
    row.status = derive_status(_as_utc(row.time_in))
    _write_audit_event(db, user, "ARRIVAL", now, latitude, longitude, accuracy)
    db.commit()
    db.refresh(row)
    return row


def check_out(db: Session, user: User, *, latitude=None, longitude=None, accuracy=None) -> DailyAttendance:
    now = datetime.now(timezone.utc)
    row = _get_or_create_daily(db, user, _today_local())
    existing_out = _as_utc(row.time_out)
    # Latest departure wins.
    if existing_out is None or now > existing_out:
        row.time_out = now
    # Status still derives from arrival (a checkout doesn't change Present/Late/Absent).
    row.status = derive_status(_as_utc(row.time_in))
    _write_audit_event(db, user, "DEPARTURE", now, latitude, longitude, accuracy)
    db.commit()
    db.refresh(row)
    return row


def month_summary(db: Session, user: User, *, month: str | None = None) -> MonthSummary:
    from calendar import monthrange

    from app.services.leave_service import classify_range

    tz = _tz()
    now_local = datetime.now(tz)
    if month:
        year, mon = (int(x) for x in month.split("-"))
    else:
        year, mon = now_local.year, now_local.month

    month_start = date(year, mon, 1)
    month_end = date(year, mon, monthrange(year, mon)[1])

    # Day classification already accounts for weekends, holidays and approved leave, so
    # "Absent" here is honest (only past Mon-Fri workdays with no record / leave / holiday).
    days = classify_range(db, user, month_start, month_end)
    present = sum(1 for d in days if d.kind == "Present")
    late = sum(1 for d in days if d.kind == "Late")
    absent = sum(1 for d in days if d.kind == "Absent")
    leave = sum(1 for d in days if d.kind == "Leave")
    return MonthSummary(
        month=f"{year:04d}-{mon:02d}",
        present_days=present,
        late_days=late,
        absent_days=absent,
        worked_days=present + late,
        leave_days=leave,
    )
