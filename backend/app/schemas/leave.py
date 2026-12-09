"""Leave, holiday, and calendar schemas."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LeaveType = Literal["annual", "medical", "unpaid"]
LeaveStatus = Literal["pending", "approved", "rejected"]


class LeaveRequestIn(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class LeaveRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    employee_name: str | None = None
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None
    status: LeaveStatus
    created_at: datetime


class LeaveDecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]


class HolidayIn(BaseModel):
    holiday_date: date
    name: str = Field(..., min_length=1, max_length=200)


class HolidayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    holiday_date: date
    name: str


class CalendarDay(BaseModel):
    day: str
    kind: Literal["Holiday", "Leave", "Weekend", "Present", "Late", "Absent", "Upcoming"]
    label: str | None = None
    check_in: str | None = None
    check_out: str | None = None
