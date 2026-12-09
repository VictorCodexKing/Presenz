"""Employee self-service router.

Lets a signed-in employee read their own attendance and perform one-tap check-in/out.
All endpoints are scoped to the current user — no admin privileges, no access to others.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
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
    today = me_service.today_status(db, current_user)
    if today.status in ("checked_in", "checked_out"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already checked in today.",
        )
    rec = me_service.record_event(
        db, current_user, event_type="ARRIVAL",
        latitude=body.latitude, longitude=body.longitude, accuracy=body.accuracy,
    )
    return CheckEventOut(status="checked_in", time=_local_hhmm(rec.event_timestamp))


@router.post("/checkout", response_model=CheckEventOut, status_code=status.HTTP_201_CREATED)
def check_out(
    body: CheckEventIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CheckEventOut:
    today = me_service.today_status(db, current_user)
    if today.status == "not_checked_in":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You must check in before checking out.",
        )
    if today.status == "checked_out":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already checked out today.",
        )
    rec = me_service.record_event(
        db, current_user, event_type="DEPARTURE",
        latitude=body.latitude, longitude=body.longitude, accuracy=body.accuracy,
    )
    return CheckEventOut(status="checked_out", time=_local_hhmm(rec.event_timestamp))
