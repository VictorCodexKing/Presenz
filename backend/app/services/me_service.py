"""Employee self-service computations and one-tap check-in/out.

Powers the employee portal:
  - today's status (not checked in / checked in / checked out), in/out times, worked minutes
  - this month's summary: Present + Late day counts (only days actually clocked in; weekends
    included). "Absent" is intentionally not inferred — a day with no check-in may be a
    legitimate day off — so it is reported as 0.
  - one-tap check-in / check-out that records an ARRIVAL / DEPARTURE with optional GPS and
    no selfie, reusing the same idempotency key (client-generated UUID).

All date/time logic uses the configured local timezone (UTC+8 by default).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AttendanceRecord, User


def _tz() -> timezone:
    return timezone(timedelta(hours=settings.timezone_offset_hours))


def _to_local(dt: datetime, tz: timezone) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz)


@dataclass
class TodayStatus:
    status: str                 # "not_checked_in" | "checked_in" | "checked_out"
    check_in: str | None        # "HH:MM" local
    check_out: str | None       # "HH:MM" local
    worked_minutes: int         # 0 if not enough data
    office_name: str | None


@dataclass
class MonthSummary:
    month: str                  # "YYYY-MM"
    present_days: int           # clocked-in days with first arrival <= work start
    late_days: int              # clocked-in days with first arrival > work start
    absent_days: int = 0        # not inferred (see module docstring)
    worked_days: int = 0        # distinct days with any arrival


def _day_window_utc(d: date, tz: timezone) -> tuple[datetime, datetime]:
    start_local = datetime.combine(d, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def today_status(db: Session, user: User) -> TodayStatus:
    tz = _tz()
    today = datetime.now(tz).date()
    start_utc, end_utc = _day_window_utc(today, tz)

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.user_id == user.id,
            AttendanceRecord.event_timestamp >= start_utc,
            AttendanceRecord.event_timestamp < end_utc,
        )
        .all()
    )
    arrivals = sorted(
        _to_local(r.event_timestamp, tz) for r in records if r.event_type == "ARRIVAL"
    )
    departures = sorted(
        _to_local(r.event_timestamp, tz) for r in records if r.event_type == "DEPARTURE"
    )

    # In = earliest arrival of the day; Out = latest departure of the day.
    first_in = arrivals[0] if arrivals else None
    last_out = departures[-1] if departures else None

    # Status reflects the MOST RECENT action (free-toggle model): checking in again after an
    # accidental checkout returns to "checked in". Ties (same timestamp) resolve to the event
    # ordering in `records`; in practice toggles are seconds apart.
    last_event = max(
        records,
        key=lambda r: r.event_timestamp,
        default=None,
    )
    if last_event is None:
        status = "not_checked_in"
    elif last_event.event_type == "ARRIVAL":
        status = "checked_in"
    else:
        status = "checked_out"

    worked = 0
    if first_in and last_out and last_out > first_in:
        worked = int((last_out - first_in).total_seconds() // 60)

    return TodayStatus(
        status=status,
        check_in=first_in.strftime("%H:%M") if first_in else None,
        check_out=last_out.strftime("%H:%M") if last_out else None,
        worked_minutes=worked,
        office_name=user.office.name if user.office else None,
    )


def month_summary(db: Session, user: User, *, month: str | None = None) -> MonthSummary:
    tz = _tz()
    now_local = datetime.now(tz)
    if month:
        year, mon = (int(x) for x in month.split("-"))
    else:
        year, mon = now_local.year, now_local.month

    month_start_local = datetime(year, mon, 1, tzinfo=tz)
    next_month = datetime(year + (mon // 12), (mon % 12) + 1, 1, tzinfo=tz)
    start_utc = month_start_local.astimezone(timezone.utc)
    end_utc = next_month.astimezone(timezone.utc)

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.user_id == user.id,
            AttendanceRecord.event_type == "ARRIVAL",
            AttendanceRecord.event_timestamp >= start_utc,
            AttendanceRecord.event_timestamp < end_utc,
        )
        .all()
    )

    work_start = time(settings.work_start_hour, settings.work_start_minute)
    # Earliest arrival per local day.
    first_by_day: dict[date, datetime] = {}
    for r in records:
        local_dt = _to_local(r.event_timestamp, tz)
        d = local_dt.date()
        if d not in first_by_day or local_dt < first_by_day[d]:
            first_by_day[d] = local_dt

    present = late = 0
    for first in first_by_day.values():
        if first.time() > work_start:
            late += 1
        else:
            present += 1

    return MonthSummary(
        month=f"{year:04d}-{mon:02d}",
        present_days=present,
        late_days=late,
        absent_days=0,
        worked_days=len(first_by_day),
    )


def record_event(db: Session, user: User, *, event_type: str, latitude, longitude, accuracy):
    """One-tap check-in/out: insert an ARRIVAL/DEPARTURE with optional GPS, no selfie.

    GPS is recorded when provided. The record carries a fresh client_event_id so it shares
    the same idempotent, auditable shape as synced mobile records.
    """
    record = AttendanceRecord(
        client_event_id=uuid.uuid4(),
        user_id=user.id,
        event_type=event_type,
        event_timestamp=datetime.now(timezone.utc),
        gps_latitude=latitude,
        gps_longitude=longitude,
        accuracy=accuracy,
        image_object_key=None,
        server_distance_m=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
