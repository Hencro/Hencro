from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from hencro.domain.market_data import Candle
from hencro.services.balanced_replay import replay_balanced


def make_candles(n=60):
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    result = []
    for i in range(n):
        opened = start + timedelta(minutes=i)
        price = D(50000 + i * 12 + (35 if i % 2 else -35))
        result.append(Candle(
            instrument_id="crypto:btc-eur", symbol="BTC/EUR", interval="1m",
            open=price, high=price + 40, low=price - 40, close=price + 5,
            volume=D(1), currency="EUR", provider="test",
            opened_at=opened, closed_at=opened + timedelta(minutes=1),
        ))
    return result


def test_replay_is_deterministic_and_reports_all_variants():
    candles = make_candles()
    result = replay_balanced(candles)
    assert result == replay_balanced(candles)
    assert result["paper_only"]
    assert result["candles"] == 60
    assert len(result["scenarios"]) == 2
    for scenario in result["scenarios"]:
        assert [x["leverage"] for x in scenario["variants"]] == [2, 3, 5]
        for account in scenario["variants"]:
            assert account["max_sampled_drawdown_pct"] >= 0
            assert account["closed_trades"] >= account["winning_trades"]


def test_replay_rejects_duplicate_or_insufficient_data():
    candles = make_candles()
    with pytest.raises(ValueError):
        replay_balanced(candles[:30])
    with pytest.raises(ValueError):
        replay_balanced([candles[0]] + candles)
    with pytest.raises(ValueError):
        replay_balanced(candles, spread_bps=26)
