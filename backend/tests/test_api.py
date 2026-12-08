"""Integration tests against the real FastAPI app (SQLite-backed).

Covers Module 2 acceptance criteria:
  - login returns tokens + geofence payload
  - re-POSTing the same client_event_id returns success with status "duplicate" and
    creates no second row / no second image
  - selfie is persisted via the storage backend
  - admin export returns CSV; non-admin gets 403
"""
import io
import json
import uuid

from app.models import AttendanceRecord


def _login(client, identifier, password):
    r = client.post(
        "/api/v1/auth/login", json={"identifier": identifier, "password": password}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _sync(client, token, payload, image=b"\xff\xd8\xff-fake-jpeg"):
    return client.post(
        "/api/v1/attendance/sync",
        headers=_auth(token),
        data={"payload": json.dumps(payload)},
        files={"selfie": ("selfie.jpg", io.BytesIO(image), "image/jpeg")},
    )


def _payload(client_event_id):
    return {
        "client_event_id": client_event_id,
        "event_type": "ARRIVAL",
        "timestamp": "2026-12-08T01:23:45Z",
        "gps_latitude": 3.157764,
        "gps_longitude": 101.711861,
        "accuracy": 8.0,
    }


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_login_returns_tokens_and_geofence(client):
    data = _login(client, "emp@test.local", "emp-pw")
    assert data["access_token"] and data["refresh_token"]
    assert data["role"] == "employee"
    assert data["office_geofence"]["radius_meters"] == 50
    assert round(data["office_geofence"]["latitude"], 4) == 3.1578


def test_login_bad_password(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"identifier": "emp@test.local", "password": "wrong"},
    )
    assert r.status_code == 401


def test_refresh_flow(client):
    data = _login(client, "emp@test.local", "emp-pw")
    r = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]}
    )
    assert r.status_code == 200
    assert r.json()["access_token"]
    # An access token must not be accepted as a refresh token.
    bad = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": data["access_token"]}
    )
    assert bad.status_code == 401


def test_geofence_me(client):
    data = _login(client, "emp@test.local", "emp-pw")
    r = client.get("/api/v1/geofence/me", headers=_auth(data["access_token"]))
    assert r.status_code == 200
    assert r.json()["radius_meters"] == 50


def test_geofence_requires_auth(client):
    assert client.get("/api/v1/geofence/me").status_code in (401, 403)


def test_sync_stored_then_idempotent_duplicate(client, db_session):
    token = _login(client, "emp@test.local", "emp-pw")["access_token"]
    cid = str(uuid.uuid4())

    # First sync -> stored (201)
    r1 = _sync(client, token, _payload(cid))
    assert r1.status_code == 201, r1.text
    body1 = r1.json()
    assert body1["status"] == "stored"
    assert body1["client_event_id"] == cid
    assert body1["server_distance_m"] is not None
    # Image persisted
    key = f"selfies/"
    assert any(
        p.suffix == ".jpg" for p in (client.storage.base_dir).rglob("*.jpg")
    )

    # Retry same client_event_id -> duplicate, no second row
    r2 = _sync(client, token, _payload(cid), image=b"\xff\xd8\xff-different")
    assert r2.status_code in (200, 201)
    assert r2.json()["status"] == "duplicate"

    count = (
        db_session.query(AttendanceRecord)
        .filter(AttendanceRecord.client_event_id == uuid.UUID(cid))
        .count()
    )
    assert count == 1
    # Still exactly one stored image
    assert len(list(client.storage.base_dir.rglob("*.jpg"))) == 1


def test_sync_rejects_empty_selfie(client):
    token = _login(client, "emp@test.local", "emp-pw")["access_token"]
    r = _sync(client, token, _payload(str(uuid.uuid4())), image=b"")
    assert r.status_code == 422


def test_admin_export_csv_and_rbac(client):
    emp_token = _login(client, "emp@test.local", "emp-pw")["access_token"]
    # Create a record to export.
    _sync(client, emp_token, _payload(str(uuid.uuid4())))

    # Non-admin blocked.
    assert client.get("/api/v1/admin/export", headers=_auth(emp_token)).status_code == 403

    # Admin gets CSV.
    admin_token = _login(client, "admin@test.local", "admin-pw")["access_token"]
    r = client.get("/api/v1/admin/export", headers=_auth(admin_token))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("client_event_id,user_id,event_type")
    assert len(lines) == 2  # header + 1 record

    # JSON format too.
    rj = client.get(
        "/api/v1/admin/export?fmt=json", headers=_auth(admin_token)
    )
    assert rj.status_code == 200
    assert len(rj.json()) == 1
