"""CORS: API отвечает браузеру только для разрешённых адресов фронта."""


def _preflight(client, origin):
    return client.options(
        "/clients/",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )


def test_cors_allows_frontend_origin(client):
    resp = _preflight(client, "http://localhost:3000")

    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_rejects_unknown_origin(client):
    resp = _preflight(client, "https://evil.example.com")

    assert "access-control-allow-origin" not in resp.headers


def test_cors_simple_request_from_unknown_origin_has_no_allow_header(client):
    resp = client.get("/clients/", headers={"Origin": "https://evil.example.com"})

    assert "access-control-allow-origin" not in resp.headers
