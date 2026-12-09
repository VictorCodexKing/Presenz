"""Smoke tests for the unified web app, QR, server-info, and legacy redirects."""


def test_root_serves_unified_app(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    body = res.text
    # One login, role-based shell.
    assert "Trinity Technologies workspace" in body
    assert "Overview" in body
    assert "Employees" in body
    assert "Today's attendance" in body
    # Wired to both employee (/me) and admin endpoints.
    assert "/me/today" in body
    assert "/me/checkin" in body
    assert "/admin/overview" in body
    assert "/admin/employees" in body
    assert "/admin/export" in body
    assert "auth/login" in body
    assert "checkin-qr" in body


def test_legacy_paths_redirect_to_root(client):
    for path in ("/portal", "/checkin"):
        res = client.get(path, follow_redirects=False)
        assert res.status_code in (307, 308)
        assert res.headers["location"] == "/"


def test_checkin_qr_is_svg(client):
    res = client.get("/api/v1/web/checkin-qr")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/svg+xml"
    assert b"<svg" in res.content


def test_server_info_shape(client):
    res = client.get("/api/v1/web/server-info")
    assert res.status_code == 200
    data = res.json()
    assert "lan_url" in data
    assert "request_base" in data
    assert data["request_base"].startswith("http")


def test_health_still_ok(client):
    assert client.get("/health").json() == {"status": "ok"}
