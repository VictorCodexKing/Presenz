"""DailyAttendance — one consolidated row per employee per day.

Industry-standard "daily summary" model (one row per person per workday): check-in/out are
UPSERTs into this single row, so repeated taps can never create extra rows (spam-proof).
`time_in` keeps the earliest arrival and `time_out` the latest departure of the day — the
payroll-standard rule so a later re-tap cannot hide lateness.

`status` (Present / Late / Absent) is DERIVED from `time_in` vs the configured work-start
time and recomputed on every write; it is stored here for fast reads and reporting.

The detailed event table (`attendance_records`) is retained as the verified / mobile audit
trail (GPS + selfie); this table is the clean source of truth the web UI reads.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

VALID_STATUSES = ("Present", "Late", "Absent")


class DailyAttendance(Base):
    __tablename__ = "daily_attendance"
    __table_args__ = (
        UniqueConstraint("user_id", "work_date", name="uq_daily_user_date"),
        CheckConstraint(
            "status IN ('Present', 'Late', 'Absent')", name="ck_daily_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # Local (MYT) calendar date this row summarises.
    work_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Earliest arrival / latest departure of the day (UTC timestamps).
    time_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[str] = mapped_column(String(10), nullable=False, default="Absent")

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship()  # noqa: F821
