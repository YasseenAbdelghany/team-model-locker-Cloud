"""The web dashboard is served at / without a token, with security headers, and calls only this API."""


def test_dashboard_is_served_at_root(anon):
    r = anon.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<title>Team Model Locker</title>" in r.text


def test_dashboard_security_headers(anon):
    h = anon.get("/").headers
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"


def test_dashboard_loads_no_external_scripts(anon):
    html = anon.get("/").text
    assert "<script src" not in html and "cdn" not in html.lower()


def test_dashboard_is_not_in_the_api_schema(anon):
    assert "/" not in anon.get("/openapi.json").json()["paths"]
