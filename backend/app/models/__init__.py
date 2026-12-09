"""Model package.

Importing the models here ensures they are all registered on `Base.metadata` before
Alembic autogenerate or `create_all` runs.
"""
from app.models.attendance import AttendanceRecord
from app.models.daily_attendance import DailyAttendance
from app.models.leave import Holiday, LeaveRequest
from app.models.office import Office
from app.models.user import User

__all__ = [
    "User",
    "Office",
    "AttendanceRecord",
    "DailyAttendance",
    "Holiday",
    "LeaveRequest",
]
