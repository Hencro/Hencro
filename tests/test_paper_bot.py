from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from conftest import TEST_ACCESS_KEY

from hencro.api import main
from hencro.domain.market_data import Candle
from hencro.domain.models import TradingMode
from hencro.services.candle_store import CandleStore
from hencro.services.portfolio import PaperPortfolio


client = TestClient(main.app, headers={"Authorization": "Bearer " + TEST_ACCESS_KEY})


def setup_function():
    main.settings.mode = TradingMode.ASSISTED
    main.portfolio = PaperPortfolio()
    main.bot_state.running = False
    main.bot_state.last_processed_candle = None
    main.bot_state.last_signal = "hold"
    main.bot_state.last_message = "Bot is stopped."
    main.bot_state.simulated_orders = 0
    main._bot_processed_candles.clear()


def make_candles(store):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    closes = [10, 9, 8, 7, 8, 10]
    for index, value in enumerate(closes):
        price = Decimal(str(value))
        opened = start + timedelta(hours=index)
        store.save(Candle(
            instrument_id="crypto:btc-eur",
            symbol="BTC/EUR",
            interval="1h",
            open=price,
            high=price + Decimal("0.5"),
            low=price - Decimal("0.5"),
            close=price,
            volume=Decimal("100"),
            currency="EUR",
            provider="unit-test",
            opened_at=opened,
            closed_at=opened + timedelta(hours=1),
        ))


def test_bot_requires_automatic_mode_to_start():
    response = client.post("/api/v1/bot/start")
    assert response.status_code == 409
    assert "automatic mode" in response.json()["detail"]


def test_bot_waits_without_candles_and_does_not_create_orders(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "candle_store", CandleStore(tmp_path / "empty.sqlite3"))
    client.put("/api/v1/settings/mode", params={"mode": "automatic"})
    assert client.post("/api/v1/bot/start").status_code == 200

    response = client.post("/api/v1/bot/tick", json={
        "instrument_id": "crypto:btc-eur",
        "interval": "1h",
        "fast_period": 2,
        "slow_period": 4,
    })

    assert response.status_code == 200
    assert response.json()["status"] == "waiting_for_data"
    assert client.get("/api/v1/portfolio").json()["recent_trades"] == []


def test_bot_executes_one_paper_buy_for_a_new_crossover(tmp_path, monkeypatch):
    store = CandleStore(tmp_path / "market.sqlite3")
    make_candles(store)
    monkeypatch.setattr(main, "candle_store", store)
    client.put("/api/v1/settings/mode", params={"mode": "automatic"})
    assert client.post("/api/v1/bot/start").status_code == 200

    payload = {
        "instrument_id": "crypto:btc-eur",
        "interval": "1h",
        "fast_period": 2,
        "slow_period": 4,
        "order_budget_eur": 50,
    }
    response = client.post("/api/v1/bot/tick", json=payload)

    assert response.status_code == 200
    assert response.json()["status"] == "simulated"
    assert response.json()["signal"] == "buy"
    assert response.json()["order"]["environment"] == "paper"
    assert response.json()["bot"]["simulated_orders"] == 1
    assert len(client.get("/api/v1/portfolio").json()["recent_trades"]) == 1

    repeated = client.post("/api/v1/bot/tick", json=payload)
    assert repeated.status_code == 200
    assert repeated.json()["status"] == "already_processed"
    assert len(client.get("/api/v1/portfolio").json()["recent_trades"]) == 1


def test_bot_stop_prevents_further_ticks():
    client.put("/api/v1/settings/mode", params={"mode": "automatic"})
    client.post("/api/v1/bot/start")
    assert client.post("/api/v1/bot/stop").json()["running"] is False
    response = client.post("/api/v1/bot/tick", json={})
    assert response.status_code == 409
