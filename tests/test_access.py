from fastapi.testclient import TestClient

from conftest import TEST_ACCESS_KEY
from hencro.api import main


def test_public_health_and_protected_private_routes():
    client = TestClient(main.app)
    assert client.get("/health").status_code == 200
    before = main.bot_state.running
    for method, path in [
        ("GET", "/api/v1/auth/session"),
        ("GET", "/api/v1/bot/status"),
        ("GET", "/api/v1/bot/leveraged-paper"),
        ("GET", "/api/v1/market-data/live/status"),
        ("GET", "/api/v1/portfolio"),
        ("GET", "/docs"),
        ("GET", "/openapi.json"),
        ("POST", "/api/v1/bot/start"),
        ("POST", "/api/v1/bot/stop"),
        ("POST", "/api/v1/bot/tick"),
        ("PUT", "/api/v1/settings/mode?mode=automatic"),
        ("POST", "/api/v1/orders/propose"),
        ("POST", "/api/v1/orders/approve/approval_1"),
        ("POST", "/api/v1/market-data/kraken/sync"),
        ("POST", "/api/v1/backtests/balanced"),
        ("POST", "/api/v1/backtests/research"),
    ]:
        result = client.request(method, path)
        assert result.status_code == 401, (method, path)
        assert result.headers["cache-control"] == "no-store"
    assert main.bot_state.running == before


def test_wrong_key_and_query_parameter_rejected():
    client = TestClient(main.app)
    assert client.get("/api/v1/auth/session", headers={"Authorization": "Bearer " + "x" * 40}).status_code == 401
    assert client.get("/api/v1/auth/session", params={"key": TEST_ACCESS_KEY}).status_code == 401


def test_correct_key_grants_access_without_caching():
    client = TestClient(main.app, headers={"Authorization": "Bearer " + TEST_ACCESS_KEY})
    result = client.get("/api/v1/auth/session")
    assert result.status_code == 200
    assert result.json() == {"authenticated": True, "paper_only": True}
    assert result.headers["cache-control"] == "no-store"
    assert client.get("/api/v1/bot/status").status_code == 200


def test_missing_or_invalid_configuration_fails_closed(monkeypatch):
    client = TestClient(main.app)
    for key in ["", "weak", " " * 40]:
        monkeypatch.setenv("HENCRO_ACCESS_KEY", key)
        assert client.get("/api/v1/bot/status").status_code == 503
        assert client.post("/api/v1/bot/start").status_code == 503
        assert client.get("/health").status_code == 200


def test_browser_preflight_allows_authorization_not_private_data():
    client = TestClient(main.app)
    headers = {
        "Origin": "https://hencro.github.io",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }
    preflight = client.options("/api/v1/auth/session", headers=headers)
    assert preflight.status_code == 200
    assert "authorization" in preflight.headers["access-control-allow-headers"].lower()
    result = client.get("/api/v1/auth/session", headers={"Origin": headers["Origin"]})
    assert result.status_code == 401
    assert result.headers["access-control-allow-origin"] == headers["Origin"]
