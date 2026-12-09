"""AttendanceRecord model — the idempotent sink for synced attendance events.

The `client_event_id` is generated on the device (UUID v4) and carries a UNIQUE constraint:
it is the single source of truth for idempotency. A retried sync of a known id is detected
here and does NOT create a second row.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

VALID_EVENT_TYPES = ("ARRIVAL", "DEPARTURE")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('ARRIVAL', 'DEPARTURE')",
            name="ck_attendance_event_type",
        ),
        # Idempotency key from the device.
        Index("uq_attendance_client_event_id", "client_event_id", unique=True),
        # Duplicate-window guard: fast lookup of a user's events by type over time.
        # Day-bucketing for the (user_id, event_type, date) check is done in the sync
        # service by bounding event_timestamp, which this index supports efficiently.
        Index(
            "ix_attendance_user_type_ts",
            "user_id",
            "event_type",
            "event_timestamp",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        GUID(), primary_key=True, default=uuid.uuid4
    )
    client_event_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)

    # ISO 8601 UTC timestamp captured on the device at the moment of verification.
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # GPS is captured when available. The verified (mobile/selfie) flow always sets these;
    # the one-tap web portal records them only if the browser grants location, so they are
    # nullable at the model level.
    gps_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Storage key/path of the selfie binary. Null for one-tap web check-ins (no selfie).
    image_object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Server-side re-validated distance from office center (defense in depth).
    server_distance_m: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="attendance_records")  # noqa: F821
