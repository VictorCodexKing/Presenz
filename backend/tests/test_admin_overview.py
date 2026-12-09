"""Tests for the admin overview + employees endpoints.

Overview reads the consolidated daily_attendance table, so these tests seed that table
directly (deterministic, no dependence on wall-clock time).
"""
from datetime import datetime, time, timedelta, timezone

from app.models import DailyAttendance, User

MYT = timezone(timedelta(hours=8))


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


def _emp_id(db_session):
    return db_session.query(User).filter(User.email == "emp@test.local").one().id


def _seed_daily(db_session, *, in_hhmm=None, out_hhmm=None, status):
    """Create today's daily row for the test employee with given MYT in/out times."""
    today_local = datetime.now(MYT).date()

    def _utc(hh, mm):
        return datetime.combine(today_local, time(hh, mm), tzinfo=MYT).astimezone(timezone.utc)

    row = DailyAttendance(
        user_id=_emp_id(db_session),
        work_date=today_local,
        time_in=_utc(*map(int, in_hhmm.split(":"))) if in_hhmm else None,
        time_out=_utc(*map(int, out_hhmm.split(":"))) if out_hhmm else None,
        status=status,
    )
    db_session.add(row)
    db_session.commit()


def test_employees_endpoint_lists_only_employees(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    r = client.get("/api/v1/admin/employees", headers=_auth(admin))
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["full_name"] == "Emp Tester"
    assert data[0]["role"] == "employee"


def test_employees_requires_admin(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    assert client.get("/api/v1/admin/employees", headers=_auth(emp)).status_code == 403


def test_overview_absent_when_no_row(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    d = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert d["employees"] == 1
    assert d["absent"] == 1
    assert d["on_time"] == 0 and d["late"] == 0
    assert d["rows"][0]["status"] == "Absent"
    assert d["rows"][0]["name"] == "Emp Tester"


def test_overview_present(client, db_session):
    _seed_daily(db_session, in_hhmm="08:30", status="Present")
    admin = _login(client, "admin@test.local", "admin-pw")
    d = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert d["on_time"] == 1 and d["late"] == 0 and d["absent"] == 0
    row = d["rows"][0]
    assert row["status"] == "Present"
    assert row["in_time"] == "08:30"
    assert row["out_time"] is None


def test_overview_late_with_out(client, db_session):
    _seed_daily(db_session, in_hhmm="09:45", out_hhmm="17:10", status="Late")
    admin = _login(client, "admin@test.local", "admin-pw")
    d = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert d["late"] == 1 and d["on_time"] == 0 and d["absent"] == 0
    row = d["rows"][0]
    assert row["in_time"] == "09:45"
    assert row["out_time"] == "17:10"
    assert row["status"] == "Late"
