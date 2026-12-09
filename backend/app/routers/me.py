"""Employee self-service router.

One-tap check-in/out that upserts a single daily row (spam-proof), plus personal reads.
All endpoints are scoped to the current user.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.db.base import get_db
from app.models import User
from app.schemas.me import (
    CheckEventIn,
    CheckEventOut,
    MonthSummaryOut,
    ProfileOut,
    TodayStatusOut,
)
from app.services import me_service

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
