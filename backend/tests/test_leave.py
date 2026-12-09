"""Tests for leave requests, holidays, and leave/holiday-aware day classification."""
from datetime import date, timedelta


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


def _next_weekday(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def test_employee_requests_leave_pending(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    start = _next_weekday(date.today() + timedelta(days=3))
    r = client.post(
        "/api/v1/me/leave",
        headers=_auth(emp),
        json={"leave_type": "annual", "start_date": start.isoformat(), "end_date": start.isoformat(), "reason": "trip"},
    )
    assert r.status_code == 201
    assert r.json()["status"] == "pending"
    assert r.json()["leave_type"] == "annual"

    mine = client.get("/api/v1/me/leave", headers=_auth(emp)).json()
    assert len(mine) == 1 and mine[0]["status"] == "pending"


def test_admin_approves_leave_and_it_shows_on_calendar(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    admin = _login(client, "admin@test.local", "admin-pw")

    # Use a past weekday so it's a workday (would be Absent without leave).
    target = date.today() - timedelta(days=1)
    while target.weekday() >= 5:
        target -= timedelta(days=1)

    r = client.post(
        "/api/v1/me/leave", headers=_auth(emp),
        json={"leave_type": "medical", "start_date": target.isoformat(), "end_date": target.isoformat()},
    )
    leave_id = r.json()["id"]

    # Admin sees it pending, then approves.
    pending = client.get("/api/v1/admin/leave?status_filter=pending", headers=_auth(admin)).json()
    assert any(p["id"] == leave_id for p in pending)

    dec = client.post(f"/api/v1/admin/leave/{leave_id}/decision", headers=_auth(admin), json={"decision": "approved"})
    assert dec.status_code == 200 and dec.json()["status"] == "approved"

    # Calendar for that month marks the day as Leave (not Absent).
    cal = client.get(f"/api/v1/me/calendar?month={target.strftime('%Y-%m')}", headers=_auth(emp)).json()
    day = next(d for d in cal if d["day"] == target.isoformat())
    assert day["kind"] == "Leave"


def test_admin_holiday_crud_and_calendar(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    emp = _login(client, "emp@test.local", "emp-pw")

    target = date.today() - timedelta(days=2)
    while target.weekday() >= 5:
        target -= timedelta(days=1)

    r = client.post("/api/v1/admin/holidays", headers=_auth(admin), json={"holiday_date": target.isoformat(), "name": "Test Holiday"})
    assert r.status_code == 201
    hid = r.json()["id"]

    # Duplicate date rejected.
    dup = client.post("/api/v1/admin/holidays", headers=_auth(admin), json={"holiday_date": target.isoformat(), "name": "Again"})
    assert dup.status_code == 409

    cal = client.get(f"/api/v1/me/calendar?month={target.strftime('%Y-%m')}", headers=_auth(emp)).json()
    day = next(d for d in cal if d["day"] == target.isoformat())
    assert day["kind"] == "Holiday"
    assert day["label"] == "Test Holiday"

    # Delete.
    assert client.delete(f"/api/v1/admin/holidays/{hid}", headers=_auth(admin)).status_code == 204
    assert client.get("/api/v1/admin/holidays", headers=_auth(admin)).json() == []


def test_weekend_is_never_absent(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    # Find a recent Saturday.
    d = date.today()
    while d.weekday() != 5:
        d -= timedelta(days=1)
    cal = client.get(f"/api/v1/me/calendar?month={d.strftime('%Y-%m')}", headers=_auth(emp)).json()
    sat = next(x for x in cal if x["day"] == d.isoformat())
    assert sat["kind"] == "Weekend"


def test_leave_endpoints_require_admin(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    assert client.get("/api/v1/admin/leave", headers=_auth(emp)).status_code == 403
    assert client.post("/api/v1/admin/holidays", headers=_auth(emp), json={"holiday_date": "2026-12-25", "name": "X"}).status_code == 403


def test_app_has_calendar_ui(client):
    body = client.get("/").text
    assert "/me/calendar" in body
    assert "Request leave" in body
    assert "Public holidays" in body
    assert "Leave Requests" in body
