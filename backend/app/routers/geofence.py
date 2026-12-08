"""Geofence router: returns the authenticated user's office geofence."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_current_user
from app.models import User
from app.schemas.auth import GeofencePayload

router = APIRouter(prefix="/geofence", tags=["geofence"])


@router.get("/me", response_model=GeofencePayload)
def my_geofence(current_user: User = Depends(get_current_user)) -> GeofencePayload:
    if current_user.office is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No office geofence assigned to this user",
        )
    return GeofencePayload.model_validate(current_user.office)
