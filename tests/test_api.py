from hencro.api.main import app
from hencro.domain.models import TradingMode
from hencro.services.portfolio import PaperPortfolio
from fastapi.testclient import TestClient
from conftest import TEST_ACCESS_KEY

client = TestClient(app, headers={"Authorization": "Bearer " + TEST_ACCESS_KEY})


def setup_function():
    from hencro.api import main
    main.settings.mode = TradingMode.ASSISTED
    main.approvals.clear()
    main.portfolio = PaperPortfolio()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_instrument_catalog_lists_all_target_asset_classes():
    response = client.get("/api/v1/instruments")
    assert response.status_code == 200
    assert {item["asset_class"] for item in response.json()} == {
        "crypto", "equity", "etf", "commodity", "fx"
    }
    assert all(item["live_enabled"] is False for item in response.json())
    assert all(item["status"] == "catalog_only" for item in response.json())


def test_instrument_catalog_can_filter_by_asset_class():
    response = client.get("/api/v1/instruments", params={"asset_class": "crypto"})
    assert response.status_code == 200
    assert [item["symbol"] for item in response.json()] == ["BTC/EUR"]


def test_assisted_order_requires_approval_and_updates_portfolio_after_approval():
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "buy",
        "quantity": 0.001,
        "reference_price": 60000
    })
    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_approval"
    assert client.get("/api/v1/portfolio").json()["cash_eur"] == 100.0

    approval = client.post(
        f"/api/v1/orders/approve/{response.json()['approval_id']}"
    )
    assert approval.status_code == 200
    assert approval.json()["status"] == "simulated"
    portfolio = client.get("/api/v1/portfolio").json()
    assert portfolio["cash_eur"] == 39.84
    assert portfolio["holdings"][0]["quantity"] == 0.001


def test_mode_endpoint_accepts_raw_json_string_body():
    response = client.put("/api/v1/settings/mode", json="automatic")
    assert response.status_code == 200
    assert response.json()["mode"] == "automatic"


def test_automatic_mode_simulates_order_and_updates_portfolio():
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
    portfolio = client.get("/api/v1/portfolio").json()
    assert portfolio["starting_cash_eur"] == 100.0
    assert portfolio["cash_eur"] == 39.84
    assert portfolio["fees_paid_eur"] == 0.16


def test_risk_limit_rejects_large_order():
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "buy",
        "quantity": 1,
        "reference_price": 60000
    })
    assert response.status_code == 422


def test_portfolio_rejects_sell_without_position():
    response = client.post("/api/v1/orders/propose", json={
        "symbol": "BTC/EUR",
        "side": "sell",
        "quantity": 0.001,
        "reference_price": 60000
    })
    assert response.status_code == 200
    approval = client.post(
        f"/api/v1/orders/approve/{response.json()['approval_id']}"
    )
    assert approval.status_code == 422
