from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from conftest import TEST_ACCESS_KEY

from hencro.api import main
from hencro.domain.market_data import Candle
from hencro.services.candle_store import CandleStore


client = TestClient(main.app, headers={"Authorization": "Bearer " + TEST_ACCESS_KEY})


def test_kraken_sync_persists_completed_candles(tmp_path, monkeypatch):
    store = CandleStore(tmp_path / "market.sqlite3")
    opened = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    candle = Candle(
        instrument_id="crypto:btc-eur",
        symbol="BTC/EUR",
        interval="1h",
        open=Decimal("60000"),
        high=Decimal("61000"),
        low=Decimal("59000"),
        close=Decimal("60500"),
        volume=Decimal("1.2"),
        currency="EUR",
        provider="kraken",
        opened_at=opened,
        closed_at=opened + timedelta(hours=1),
    )
    monkeypatch.setattr(main, "candle_store", store)
    monkeypatch.setattr(main, "fetch_kraken_ohlc", lambda interval: [candle])

    response = client.post("/api/v1/market-data/kraken/sync?interval=1h&limit=100")

    assert response.status_code == 200
    assert response.json()["stored"] == 1
    assert response.json()["provider"] == "kraken"
    assert store.get("crypto:btc-eur", "1h")[0].close == Decimal("60500")


def test_kraken_sync_rejects_invalid_interval():
    response = client.post("/api/v1/market-data/kraken/sync?interval=2h")
    assert response.status_code == 422
