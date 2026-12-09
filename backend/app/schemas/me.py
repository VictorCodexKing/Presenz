"""Employee self-service schemas."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    full_name: str | None
    email: str
    role: str
    office_name: str | None = None


class TodayStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: Literal["Present", "Late", "Absent"]
    checked_in: bool
    check_in: str | None
    check_out: str | None
    worked_minutes: int
    office_name: str | None


class MonthSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    month: str
    present_days: int
    late_days: int
    absent_days: int
    worked_days: int
    leave_days: int = 0


class CheckEventIn(BaseModel):
    # Optional GPS captured by the browser; the one-tap flow never blocks on it.
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)


class CheckEventOut(BaseModel):
    action: Literal["checked_in", "checked_out"]
    status: Literal["Present", "Late", "Absent"]  # derived day status
    time: str  # "HH:MM" local
