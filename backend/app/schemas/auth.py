"""Auth request/response schemas."""
import uuid

from pydantic import BaseModel, ConfigDict, Field


class GeofencePayload(BaseModel):
    """Office geofence returned on login and from GET /geofence/me."""

    model_config = ConfigDict(from_attributes=True)

    latitude: float
    longitude: float
    radius_meters: int


class LoginRequest(BaseModel):
    # Accepts either an email or a username in the same field.
    identifier: str = Field(..., min_length=1, description="Email or username")
    password: str = Field(..., min_length=1)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LoginResponse(TokenPair):
    user_id: uuid.UUID
    role: str
    office_geofence: GeofencePayload | None = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
