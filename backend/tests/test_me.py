"""Tests for the employee self-service (/me) endpoints and the portal page."""


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


def test_unified_app_has_employee_pieces(client):
    # The employee experience now lives in the single app served at "/".
    res = client.get("/")
    assert res.status_code == 200
    body = res.text
    assert "/me/today" in body
    assert "/me/checkin" in body
    assert "Malaysia Time (MYT)" in body


def test_profile(client):
    t = _login(client, "emp@test.local", "emp-pw")
    r = client.get("/api/v1/me/profile", headers=_auth(t))
    assert r.status_code == 200
    d = r.json()
    assert d["email"] == "emp@test.local"
    assert d["full_name"] == "Emp Tester"
    assert d["office_name"] == "Test HQ"


def test_today_starts_absent(client):
    t = _login(client, "emp@test.local", "emp-pw")
    r = client.get("/api/v1/me/today", headers=_auth(t))
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "Absent"
    assert d["checked_in"] is False
    assert d["check_in"] is None and d["check_out"] is None
    assert d["worked_minutes"] == 0


def test_one_tap_checkin_then_checkout_flow(client):
    t = _login(client, "emp@test.local", "emp-pw")

    r1 = client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    assert r1.status_code == 201, r1.text
    assert r1.json()["action"] == "checked_in"
    assert r1.json()["status"] in ("Present", "Late")

    today = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert today["checked_in"] is True
    assert today["check_in"] is not None
    assert today["check_out"] is None

    r3 = client.post(
        "/api/v1/me/checkout",
        headers=_auth(t),
        json={"latitude": 3.157764, "longitude": 101.711861, "accuracy": 9.0},
    )
    assert r3.status_code == 201
    assert r3.json()["action"] == "checked_out"

    today2 = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert today2["checked_in"] is False
    assert today2["check_out"] is not None


def test_spam_does_not_create_many_rows(client, db_session):
    """Core anti-abuse guarantee: repeated taps upsert ONE daily row, not many."""
    from app.models import DailyAttendance

    t = _login(client, "emp@test.local", "emp-pw")
    for _ in range(6):
        client.post("/api/v1/me/checkin", headers=_auth(t), json={})
        client.post("/api/v1/me/checkout", headers=_auth(t), json={})

    rows = db_session.query(DailyAttendance).all()
    assert len(rows) == 1  # one consolidated row despite 12 taps


def test_checkin_after_checkout_keeps_earliest_in(client):
    """Earliest arrival wins; a later re-tap cannot erase the original in-time."""
    t = _login(client, "emp@test.local", "emp-pw")
    client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    first_in = client.get("/api/v1/me/today", headers=_auth(t)).json()["check_in"]

    client.post("/api/v1/me/checkout", headers=_auth(t), json={})
    assert client.get("/api/v1/me/today", headers=_auth(t)).json()["checked_in"] is False

    # Re-check-in: back to clocked-in, original earliest in-time preserved.
    client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    after = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert after["checked_in"] is True
    assert after["check_in"] == first_in


def test_summary_counts_only_clocked_in_days(client):
    t = _login(client, "emp@test.local", "emp-pw")
    # No records yet -> all zero, absent is not inferred.
    s0 = client.get("/api/v1/me/summary", headers=_auth(t)).json()
    assert s0["present_days"] == 0 and s0["late_days"] == 0 and s0["absent_days"] == 0

    # One check-in today -> one clocked-in day counted (present or late depending on time).
    client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    s1 = client.get("/api/v1/me/summary", headers=_auth(t)).json()
    assert s1["worked_days"] == 1
    assert s1["present_days"] + s1["late_days"] == 1
    assert s1["absent_days"] == 0


def test_me_requires_auth(client):
    assert client.get("/api/v1/me/today").status_code in (401, 403)
