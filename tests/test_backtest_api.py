from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from conftest import TEST_ACCESS_KEY

from hencro.api import main
from hencro.domain.market_data import Candle
from hencro.services.candle_store import CandleStore


client = TestClient(main.app, headers={"Authorization": "Bearer " + TEST_ACCESS_KEY})


def test_backtest_api_runs_against_stored_candles(tmp_path, monkeypatch):
    store = CandleStore(tmp_path / "test-market.sqlite3")
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for index in range(40):
        price = Decimal("100") + Decimal(index) / Decimal("2")
        opened = start + timedelta(days=index)
        store.save(Candle(
            instrument_id="equity:TEST",
            symbol="TEST",
            interval="1d",
            open=price,
            high=price + Decimal("1"),
            low=price - Decimal("1"),
            close=price,
            volume=Decimal("1000"),
            currency="EUR",
            provider="test-provider",
            opened_at=opened,
            closed_at=opened + timedelta(days=1),
        ))
    monkeypatch.setattr(main, "candle_store", store)

    response = client.post("/api/v1/backtests/sma", json={
        "instrument_id": "equity:TEST",
        "interval": "1d",
        "limit": 100,
        "initial_cash": "10000",
        "fee_rate": "0.001",
        "fast_period": 3,
        "slow_period": 8,
    })

    assert response.status_code == 200
    result = response.json()
    assert result["symbol"] == "TEST"
    assert result["strategy"] == "sma_crossover"
    assert result["candles_tested"] == 40
    assert result["metrics"]["initial_cash"] == "10000"
    assert result["assumptions"]


def test_backtest_api_requires_enough_stored_candles(tmp_path, monkeypatch):
    monkeypatch.setattr(
        main,
        "candle_store",
        CandleStore(tmp_path / "empty-market.sqlite3"),
    )
    response = client.post("/api/v1/backtests/sma", json={
        "instrument_id": "equity:TEST",
        "interval": "1d",
        "fast_period": 3,
        "slow_period": 8,
    })
    assert response.status_code == 422
    assert "Not enough stored candles" in response.json()["detail"]
