"""Smoke test for the web admin dashboard route."""


def test_root_serves_dashboard_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    body = res.text
    # Key markers of the dashboard page.
    assert "Presenz" in body
    assert "Attendance Admin" in body
    assert "/api/v1" in body          # API base used by the page's JS
    assert "/admin/export" in body    # records endpoint the dashboard calls
    assert "auth/login" in body       # login call


def test_health_still_ok(client):
    assert client.get("/health").json() == {"status": "ok"}
