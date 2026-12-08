"""Attendance sync service — idempotent ingestion of a single attendance event.

Idempotency is anchored on `client_event_id`:
  1. If a record with that id already exists, return ("duplicate", existing) WITHOUT
     storing a second image or row. Safe for the client to mark synced + purge.
  2. Otherwise store the selfie, insert the row, and return ("stored", record).
  3. A concurrent insert racing on the same id is caught via the DB UNIQUE constraint and
     resolved as a duplicate (the first writer wins).

The server independently recomputes the Haversine distance from the user's office center as
defense in depth; it records the distance but does not reject here (the client already gated
capture, and attendance taken offline must not be silently dropped on sync).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AttendanceRecord, User
from app.schemas.attendance import AttendanceSyncPayload
from app.services.geo import haversine_meters
from app.storage.base import StorageBackend


@dataclass
class SyncResult:
    status: Literal["stored", "duplicate"]
    record: AttendanceRecord


def _object_key(user_id: uuid.UUID, client_event_id: uuid.UUID) -> str:
    """Stable, collision-free storage key for a selfie."""
    return f"selfies/{user_id}/{client_event_id}.jpg"


def _server_distance(user: User, payload: AttendanceSyncPayload) -> float | None:
    office = user.office
    if office is None:
        return None
    return haversine_meters(
        payload.gps_latitude, payload.gps_longitude, office.latitude, office.longitude
    )


def sync_attendance(
    db: Session,
    *,
    user: User,
    payload: AttendanceSyncPayload,
    image_bytes: bytes,
    storage: StorageBackend,
) -> SyncResult:
    # 1. Idempotency: already ingested?
    existing = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.client_event_id == payload.client_event_id)
        .one_or_none()
    )
    if existing is not None:
        return SyncResult(status="duplicate", record=existing)

    # 2. Store selfie, compute server-side distance, insert row.
    object_key = _object_key(user.id, payload.client_event_id)
    storage.save(image_bytes, object_key=object_key, content_type="image/jpeg")

    distance = _server_distance(user, payload)
    record = AttendanceRecord(
        client_event_id=payload.client_event_id,
        user_id=user.id,
        event_type=payload.event_type,
        event_timestamp=payload.timestamp,
        gps_latitude=payload.gps_latitude,
        gps_longitude=payload.gps_longitude,
        accuracy=payload.accuracy,
        image_object_key=object_key,
        server_distance_m=distance,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        # 3. Concurrent writer won the race on the UNIQUE(client_event_id) constraint.
        db.rollback()
        winner = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.client_event_id == payload.client_event_id)
            .one()
        )
        # Our just-written image points at the same key as the winner's, so it is not orphaned.
        return SyncResult(status="duplicate", record=winner)

    db.refresh(record)
    return SyncResult(status="stored", record=record)
