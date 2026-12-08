"""Admin router: export finalized attendance records (admin-only)."""
import csv
import io
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db.base import get_db
from app.models import AttendanceRecord, User
from app.schemas.attendance import AttendanceRecordOut

router = APIRouter(prefix="/admin", tags=["admin"])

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
