from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import json

import pytest

from hencro.services.kraken_market_data import (
    KrakenMarketDataError,
    fetch_kraken_ohlc,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


def test_fetch_kraken_ohlc_returns_only_completed_candles():
    now = datetime(2026, 12, 21, 12, 30, tzinfo=timezone.utc)
    completed = int((now - timedelta(hours=2)).timestamp())
    forming = int((now - timedelta(minutes=30)).timestamp())
    payload = {"error": [], "result": {"XXBTZEUR": [
        [completed, "60000", "61000", "59000", "60500", "60050", "1.25", 10],
        [forming, "60500", "62000", "60000", "61500", "61000", "0.5", 5],
    ], "last": "123"}}

    with patch("hencro.services.kraken_market_data.urlopen", return_value=FakeResponse(payload)):
        candles = fetch_kraken_ohlc(now=now)

    assert len(candles) == 1
    assert candles[0].symbol == "BTC/EUR"
    assert candles[0].close == 60500
    assert candles[0].provider == "kraken"


def test_fetch_kraken_ohlc_rejects_unsupported_interval():
    with pytest.raises(ValueError):
        fetch_kraken_ohlc(interval="2h")


def test_fetch_kraken_ohlc_surfaces_provider_errors():
    payload = {"error": ["EGeneral:Temporary"]}
    with patch("hencro.services.kraken_market_data.urlopen", return_value=FakeResponse(payload)):
        with pytest.raises(KrakenMarketDataError):
            fetch_kraken_ohlc()
