"""Tests for the admin overview + employees endpoints."""
import io
import json
import uuid
from datetime import datetime, timedelta, timezone


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


def _sync(client, token, *, event_type, when_utc, cid=None):
    payload = {
        "client_event_id": cid or str(uuid.uuid4()),
        "event_type": event_type,
        "timestamp": when_utc.isoformat(),
        "gps_latitude": 3.157764,
        "gps_longitude": 101.711861,
        "accuracy": 8.0,
    }
    return client.post(
        "/api/v1/attendance/sync",
        headers=_auth(token),
        data={"payload": json.dumps(payload)},
        files={"selfie": ("s.jpg", io.BytesIO(b"\xff\xd8\xffdata"), "image/jpeg")},
    )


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


def test_overview_absent_when_no_arrival(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    r = client.get("/api/v1/admin/overview", headers=_auth(admin))
    assert r.status_code == 200
    d = r.json()
    assert d["employees"] == 1
    assert d["absent"] == 1
    assert d["on_time"] == 0 and d["late"] == 0
    assert d["rows"][0]["status"] == "Absent"
    assert d["rows"][0]["name"] == "Emp Tester"


def test_overview_on_time_and_late_classification(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    admin = _login(client, "admin@test.local", "admin-pw")

    # Local tz is UTC+8. 08:30 local == 00:30 UTC today -> on time.
    now_local = datetime.now(timezone(timedelta(hours=8)))
    on_time_utc = now_local.replace(hour=8, minute=30, second=0, microsecond=0).astimezone(timezone.utc)
    assert _sync(client, emp, event_type="ARRIVAL", when_utc=on_time_utc).status_code in (200, 201)

    d = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert d["on_time"] == 1
    assert d["late"] == 0
    assert d["absent"] == 0
    row = d["rows"][0]
    assert row["status"] == "Present"
    assert row["in_time"] == "08:30"
    assert row["out_time"] is None


def test_overview_counts_departure_as_out(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    admin = _login(client, "admin@test.local", "admin-pw")
    tz = timezone(timedelta(hours=8))
    now_local = datetime.now(tz)

    arr = now_local.replace(hour=9, minute=45, second=0, microsecond=0).astimezone(timezone.utc)
    dep = now_local.replace(hour=17, minute=10, second=0, microsecond=0).astimezone(timezone.utc)
    _sync(client, emp, event_type="ARRIVAL", when_utc=arr)
    _sync(client, emp, event_type="DEPARTURE", when_utc=dep)

    d = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert d["late"] == 1          # 09:45 is after 09:00
    row = d["rows"][0]
    assert row["in_time"] == "09:45"
    assert row["out_time"] == "17:10"
    assert row["status"] == "Late"
