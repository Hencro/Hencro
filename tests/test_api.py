from fastapi.testclient import TestClient

from hencro.api.main import app
from hencro.domain.models import TradingMode

client = TestClient(app)


def setup_function():
    # Reset module-level demo state between tests.
    from hencro.api import main
    main.settings.mode = TradingMode.ASSISTED
    main.approvals.clear()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_assisted_order_requires_approval():
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "buy",
        "quantity": 0.001,
        "reference_price": 60000
    })
    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_approval"
    assert "approval_id" in response.json()


def test_automatic_mode_simulates_order():
    client.put("/api/v1/settings/mode", params={"mode": "automatic"})
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "buy",
        "quantity": 0.001,
        "reference_price": 60000
    })
    assert response.status_code == 200
    assert response.json()["status"] == "simulated"
    assert response.json()["environment"] == "paper"


def test_risk_limit_rejects_large_order():
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "buy",
        "quantity": 1,
        "reference_price": 60000
    })
    assert response.status_code == 422
