"""Admin console response schemas."""
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict


class EmployeeDayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    in_time: str | None
    out_time: str | None
    status: Literal["Present", "Late", "Absent"]


class OverviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employees: int
    on_time: int
    late: int
    absent: int
    rows: list[EmployeeDayOut]


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str | None
    email: str
    username: str | None
    role: str
    is_active: bool
