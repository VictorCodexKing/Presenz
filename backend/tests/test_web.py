"""Smoke tests for the web pages: admin dashboard, check-in page, QR, server-info."""


def test_root_serves_dashboard_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    body = res.text
    # Console shell markers.
    assert "Company workspace" in body
    assert "Overview" in body
    assert "Employees" in body
    assert "Today's attendance" in body
    # Wired to the real endpoints.
    assert "/admin/overview" in body
    assert "/admin/employees" in body
    assert "/admin/export" in body
    assert "auth/login" in body
    assert "checkin-qr" in body


def test_checkin_page_served(client):
    res = client.get("/checkin")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    body = res.text
    assert "On-site attendance check-in" in body
    assert "attendance/sync" in body        # posts to the real endpoint
    assert "getUserMedia" in body           # live camera, not a file picker
    assert "crypto.randomUUID" in body      # device-generated client_event_id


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
