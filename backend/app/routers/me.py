"""Employee self-service router.

One-tap check-in/out that upserts a single daily row (spam-proof), plus personal reads.
All endpoints are scoped to the current user.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from calendar import monthrange
from datetime import date

from app.core.config import settings
from app.core.deps import get_current_user
from app.db.base import get_db
from app.models import LeaveRequest, User
from app.core.security import hash_password, verify_password
from app.schemas.admin import ChangePasswordIn
from app.schemas.leave import CalendarDay, LeaveRequestIn, LeaveRequestOut
from app.schemas.me import (
    CheckEventIn,
    CheckEventOut,
    MonthSummaryOut,
    ProfileOut,
    TodayStatusOut,
)
from app.services import leave_service, me_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/profile", response_model=ProfileOut)
def my_profile(current_user: User = Depends(get_current_user)) -> ProfileOut:
    return ProfileOut(
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role,
        office_name=current_user.office.name if current_user.office else None,
    )


@router.get("/today", response_model=TodayStatusOut)
def my_today(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TodayStatusOut:
    return TodayStatusOut.model_validate(
        me_service.today_status(db, current_user), from_attributes=True
    )


@router.get("/summary", response_model=MonthSummaryOut)
def my_summary(
    month: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MonthSummaryOut:
    return MonthSummaryOut.model_validate(
        me_service.month_summary(db, current_user, month=month), from_attributes=True
    )


def _local_hhmm(dt_utc: datetime) -> str:
    tz = timezone(timedelta(hours=settings.timezone_offset_hours))
    return dt_utc.astimezone(tz).strftime("%H:%M")


@router.post("/checkin", response_model=CheckEventOut, status_code=status.HTTP_201_CREATED)
def check_in(
    body: CheckEventIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CheckEventOut:
    # Spam-proof: upserts today's single row (earliest arrival kept).
    row = me_service.check_in(
        db, current_user,
        latitude=body.latitude, longitude=body.longitude, accuracy=body.accuracy,
    )
    return CheckEventOut(action="checked_in", status=row.status, time=_local_hhmm(row.time_in))


@router.post("/checkout", response_model=CheckEventOut, status_code=status.HTTP_201_CREATED)
def check_out(
    body: CheckEventIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CheckEventOut:
    row = me_service.check_out(
        db, current_user,
        latitude=body.latitude, longitude=body.longitude, accuracy=body.accuracy,
    )
    return CheckEventOut(action="checked_out", status=row.status, time=_local_hhmm(row.time_out))


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Self-service password change: verify current password, then set the new one."""
    if not verify_password(body.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(body.new_password)
    db.commit()


@router.get("/calendar", response_model=list[CalendarDay])
def my_calendar(
    month: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CalendarDay]:
    """Classified days for a month (default current): Holiday/Leave/Weekend/Present/Late/Absent/Upcoming."""
    if month:
        year, mon = (int(x) for x in month.split("-"))
    else:
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone(timedelta(hours=settings.timezone_offset_hours)))
        year, mon = now.year, now.month
    start = date(year, mon, 1)
    end = date(year, mon, monthrange(year, mon)[1])
    days = leave_service.classify_range(db, current_user, start, end)
    return [CalendarDay.model_validate(d, from_attributes=True) for d in days]


@router.get("/leave", response_model=list[LeaveRequestOut])
def my_leave(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LeaveRequestOut]:
    rows = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.user_id == current_user.id)
        .order_by(LeaveRequest.start_date.desc())
        .all()
    )
    return [LeaveRequestOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/leave", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED)
def request_leave(
    body: LeaveRequestIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeaveRequestOut:
    req = LeaveRequest(
        user_id=current_user.id,
        leave_type=body.leave_type,
        start_date=body.start_date,
        end_date=body.end_date,
        reason=body.reason,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return LeaveRequestOut.model_validate(req, from_attributes=True)
