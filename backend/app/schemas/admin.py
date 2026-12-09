"""Admin console response schemas."""
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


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


class EmployeeCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200)
    email: EmailStr
    username: str | None = Field(default=None, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["employee", "intern", "admin"] = "employee"


class EmployeeUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    username: str | None = Field(default=None, max_length=100)
    role: Literal["employee", "intern", "admin"] | None = None
    is_active: bool | None = None


class PasswordResetIn(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)
