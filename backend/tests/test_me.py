"""Tests for the employee self-service (/me) endpoints and the portal page."""


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


def test_portal_page_served(client):
    res = client.get("/portal")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    body = res.text
    assert "Attendance Portal" in body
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


def test_today_starts_not_checked_in(client):
    t = _login(client, "emp@test.local", "emp-pw")
    r = client.get("/api/v1/me/today", headers=_auth(t))
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "not_checked_in"
    assert d["check_in"] is None and d["check_out"] is None
    assert d["worked_minutes"] == 0


def test_one_tap_checkin_then_checkout_flow(client):
    t = _login(client, "emp@test.local", "emp-pw")

    # Check in
    r1 = client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    assert r1.status_code == 201, r1.text
    assert r1.json()["status"] == "checked_in"

    # Status now checked_in
    today = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert today["status"] == "checked_in"
    assert today["check_in"] is not None
    assert today["check_out"] is None

    # Check out (with optional GPS)
    r3 = client.post(
        "/api/v1/me/checkout",
        headers=_auth(t),
        json={"latitude": 3.157764, "longitude": 101.711861, "accuracy": 9.0},
    )
    assert r3.status_code == 201
    assert r3.json()["status"] == "checked_out"

    today2 = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert today2["status"] == "checked_out"
    assert today2["check_out"] is not None


def test_free_toggle_checkin_after_checkout_restores_checked_in(client):
    """Option A: the button is never locked. Checking in again after an accidental
    checkout restores 'checked_in' and keeps the original (earliest) check-in time."""
    t = _login(client, "emp@test.local", "emp-pw")

    client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    first_in = client.get("/api/v1/me/today", headers=_auth(t)).json()["check_in"]

    # Accidental checkout
    client.post("/api/v1/me/checkout", headers=_auth(t), json={})
    assert client.get("/api/v1/me/today", headers=_auth(t)).json()["status"] == "checked_out"

    # Check in again — always allowed, back to checked_in
    r = client.post("/api/v1/me/checkin", headers=_auth(t), json={})
    assert r.status_code == 201
    after = client.get("/api/v1/me/today", headers=_auth(t)).json()
    assert after["status"] == "checked_in"
    # Earliest arrival is preserved as the In time.
    assert after["check_in"] == first_in


def test_checkout_without_checkin_is_allowed(client):
    """Free toggle: checkout no longer requires a prior check-in (returns 201)."""
    t = _login(client, "emp@test.local", "emp-pw")
    r = client.post("/api/v1/me/checkout", headers=_auth(t), json={})
    assert r.status_code == 201
    assert r.json()["status"] == "checked_out"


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
