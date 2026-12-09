"""Attendance sync schemas.

The sync endpoint receives multipart/form-data: a JSON string part (`payload`) parsed into
`AttendanceSyncPayload`, plus the selfie file part. The response tells the client whether the
record was newly stored or was a duplicate — both outcomes are safe for the client to treat
as success and purge its local image.
"""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EventType = Literal["ARRIVAL", "DEPARTURE"]


class AttendanceSyncPayload(BaseModel):
    client_event_id: uuid.UUID
    event_type: EventType
    timestamp: datetime = Field(..., description="ISO 8601 UTC capture time")
    gps_latitude: float = Field(..., ge=-90, le=90)
    gps_longitude: float = Field(..., ge=-180, le=180)
    accuracy: float = Field(..., ge=0, description="GPS accuracy radius in metres")


class AttendanceSyncResponse(BaseModel):
    client_event_id: uuid.UUID
    status: Literal["stored", "duplicate"]
    server_distance_m: float | None = None


class AttendanceRecordOut(BaseModel):
    client_event_id: uuid.UUID
    user_id: uuid.UUID
    event_type: EventType
    event_timestamp: datetime
    # GPS is optional: one-tap web check-ins may not include a location fix.
    gps_latitude: float | None
    gps_longitude: float | None
    accuracy: float | None
    server_distance_m: float | None
    created_at: datetime
