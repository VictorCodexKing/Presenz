"""Tests for admin employee management + self-service change-password."""


def _login(client, identifier, password):
    r = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


# ---- Admin: create / update / deactivate / reset ----

def test_admin_creates_employee_who_can_login(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    r = client.post(
        "/api/v1/admin/employees", headers=_auth(admin),
        json={"full_name": "New Hire", "email": "new@trinitytech.com.my", "username": "newhire",
              "password": "NewPass#123", "role": "employee"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["email"] == "new@trinitytech.com.my"
    # The new user can log in immediately.
    assert _login(client, "new@trinitytech.com.my", "NewPass#123")


def test_create_rejects_duplicate_email(client):
    admin = _login(client, "admin@test.local", "admin-pw")
    # First create a user with a valid (non-reserved) domain, then try to duplicate it.
    client.post(
        "/api/v1/admin/employees", headers=_auth(admin),
        json={"full_name": "First", "email": "dup@trinitytech.com.my", "password": "Whatever#1"},
    )
    r = client.post(
        "/api/v1/admin/employees", headers=_auth(admin),
        json={"full_name": "Dup", "email": "dup@trinitytech.com.my", "password": "Whatever#1"},
    )
    assert r.status_code == 409


def test_create_requires_admin(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    r = client.post(
        "/api/v1/admin/employees", headers=_auth(emp),
        json={"full_name": "X", "email": "x@trinitytech.com.my", "password": "Whatever#1"},
    )
    assert r.status_code == 403


def test_update_and_deactivate_blocks_login(client, db_session):
    from app.models import User

    admin = _login(client, "admin@test.local", "admin-pw")
    emp_id = str(db_session.query(User).filter(User.email == "emp@test.local").one().id)

    # Rename.
    r = client.patch(f"/api/v1/admin/employees/{emp_id}", headers=_auth(admin), json={"full_name": "Renamed"})
    assert r.status_code == 200 and r.json()["full_name"] == "Renamed"

    # Deactivate -> employee can no longer log in.
    r2 = client.patch(f"/api/v1/admin/employees/{emp_id}", headers=_auth(admin), json={"is_active": False})
    assert r2.status_code == 200 and r2.json()["is_active"] is False
    assert client.post("/api/v1/auth/login", json={"identifier": "emp@test.local", "password": "emp-pw"}).status_code == 401


def test_admin_cannot_deactivate_self(client, db_session):
    from app.models import User

    admin_tok = _login(client, "admin@test.local", "admin-pw")
    admin_id = str(db_session.query(User).filter(User.email == "admin@test.local").one().id)
    r = client.patch(f"/api/v1/admin/employees/{admin_id}", headers=_auth(admin_tok), json={"is_active": False})
    assert r.status_code == 400


def test_admin_resets_password(client, db_session):
    from app.models import User

    admin = _login(client, "admin@test.local", "admin-pw")
    emp_id = str(db_session.query(User).filter(User.email == "emp@test.local").one().id)
    r = client.post(f"/api/v1/admin/employees/{emp_id}/reset-password", headers=_auth(admin), json={"new_password": "Reset#1234"})
    assert r.status_code == 204
    # Old password no longer works; new one does.
    assert client.post("/api/v1/auth/login", json={"identifier": "emp@test.local", "password": "emp-pw"}).status_code == 401
    assert _login(client, "emp@test.local", "Reset#1234")


# ---- Self-service change password ----

def test_change_password_flow(client):
    emp = _login(client, "emp@test.local", "emp-pw")

    # Wrong current password rejected.
    bad = client.post("/api/v1/me/change-password", headers=_auth(emp),
                      json={"current_password": "wrong", "new_password": "BrandNew#1"})
    assert bad.status_code == 400

    # Correct current password works.
    ok = client.post("/api/v1/me/change-password", headers=_auth(emp),
                     json={"current_password": "emp-pw", "new_password": "BrandNew#1"})
    assert ok.status_code == 204

    # New password logs in; old one fails.
    assert client.post("/api/v1/auth/login", json={"identifier": "emp@test.local", "password": "emp-pw"}).status_code == 401
    assert _login(client, "emp@test.local", "BrandNew#1")


def test_change_password_rejects_short(client):
    emp = _login(client, "emp@test.local", "emp-pw")
    r = client.post("/api/v1/me/change-password", headers=_auth(emp),
                    json={"current_password": "emp-pw", "new_password": "short"})
    assert r.status_code == 422  # min_length validation


def test_app_has_management_ui(client):
    body = client.get("/").text
    assert "Add employee" in body
    assert "Change password" in body
    assert "/admin/employees" in body
    assert "/me/change-password" in body
