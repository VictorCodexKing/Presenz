"""Attendance router: idempotent multipart sync of a single event."""
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.base import get_db
from app.models import User
from app.schemas.attendance import AttendanceSyncPayload, AttendanceSyncResponse
from app.services import sync_service
from app.storage import get_storage
from app.storage.base import StorageBackend

router = APIRouter(prefix="/attendance", tags=["attendance"])

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB safety cap for a compressed selfie


@router.post(
    "/sync",
    response_model=AttendanceSyncResponse,
    status_code=status.HTTP_201_CREATED,
)
async def sync_attendance(
    payload: str = Form(..., description="JSON-encoded AttendanceSyncPayload"),
    selfie: UploadFile = File(..., description="Live selfie JPEG"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: StorageBackend = Depends(get_storage),
) -> AttendanceSyncResponse:
    # Parse + validate the JSON payload part.
    try:
        parsed = AttendanceSyncPayload.model_validate_json(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid payload: {exc.errors()}",
        )

    image_bytes = await selfie.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Empty selfie file",
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Selfie exceeds maximum allowed size",
        )

    result = sync_service.sync_attendance(
        db,
        user=current_user,
        payload=parsed,
        image_bytes=image_bytes,
        storage=storage,
    )

    return AttendanceSyncResponse(
        client_event_id=result.record.client_event_id,
        status=result.status,
        server_distance_m=result.record.server_distance_m,
    )
