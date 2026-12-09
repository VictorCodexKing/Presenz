"""Admin router: overview, employee list, and export (admin-only)."""
import csv
import io
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db.base import get_db
from app.models import AttendanceRecord, User
from app.schemas.admin import EmployeeOut, OverviewOut
from app.schemas.attendance import AttendanceRecordOut
from app.services.overview_service import compute_overview

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=OverviewOut)
def overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> OverviewOut:
    """Headline counts + today's per-employee attendance for the dashboard."""
    ov = compute_overview(db)
    return OverviewOut.model_validate(ov, from_attributes=True)


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[EmployeeOut]:
    """All active employee accounts, for the Employees page."""
    users = (
        db.query(User)
        .filter(User.role == "employee", User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )
    return [EmployeeOut.model_validate(u, from_attributes=True) for u in users]

_CSV_COLUMNS = [
    "client_event_id",
    "user_id",
    "event_type",
    "event_timestamp",
    "gps_latitude",
    "gps_longitude",
    "accuracy",
    "server_distance_m",
    "created_at",
]


def _query_records(
    db: Session, date_from: date | None, date_to: date | None
) -> list[AttendanceRecord]:
    q = db.query(AttendanceRecord)
    if date_from is not None:
        start = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        q = q.filter(AttendanceRecord.event_timestamp >= start)
    if date_to is not None:
        # inclusive end-of-day
        end = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        q = q.filter(AttendanceRecord.event_timestamp <= end)
    return q.order_by(AttendanceRecord.event_timestamp.asc()).all()


@router.get("/export")
def export_attendance(
    fmt: str = Query("csv", pattern="^(csv|json)$", description="csv or json"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    records = _query_records(db, date_from, date_to)

    if fmt == "json":
        return [AttendanceRecordOut.model_validate(r, from_attributes=True) for r in records]

    # CSV streaming response
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_CSV_COLUMNS)
    writer.writeheader()
    for r in records:
        writer.writerow(
            {
                "client_event_id": r.client_event_id,
                "user_id": r.user_id,
                "event_type": r.event_type,
                "event_timestamp": r.event_timestamp.isoformat(),
                "gps_latitude": r.gps_latitude,
                "gps_longitude": r.gps_longitude,
                "accuracy": r.accuracy,
                "server_distance_m": r.server_distance_m,
                "created_at": r.created_at.isoformat(),
            }
        )
    buffer.seek(0)
    filename = f"attendance_export_{datetime.now(timezone.utc).date()}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
