from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from hencro.domain.market_data import Candle
from hencro.services.backtesting import SmaCrossStrategy, run_backtest


START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def candles_from_closes(values):
    result = []
    for index, value in enumerate(values):
        opened = START + timedelta(days=index)
        price = Decimal(str(value))
        result.append(Candle(
            instrument_id="crypto:BTC-EUR",
            symbol="BTC/EUR",
            interval="1d",
            open=price,
            high=price + Decimal("1"),
            low=price - Decimal("1"),
            close=price,
            volume=Decimal("10"),
            currency="EUR",
            provider="test",
            opened_at=opened,
            closed_at=opened + timedelta(days=1),
        ))
    return result


def test_sma_strategy_waits_until_slow_window_is_available():
    strategy = SmaCrossStrategy(fast_period=2, slow_period=3)
    assert strategy.signal([Decimal("1"), Decimal("2"), Decimal("3")], 1) == "hold"
    assert strategy.signal(
        [Decimal("1"), Decimal("2"), Decimal("3"), Decimal("4")], 2
    ) == "hold"


def test_backtest_returns_metrics_and_documents_assumptions():
    data = candles_from_closes([10, 9, 8, 7, 8, 9, 10, 11, 12, 11, 10, 9, 8, 7, 6])
    result = run_backtest(
        data,
        SmaCrossStrategy(fast_period=2, slow_period=4),
        initial_cash=Decimal("1000"),
        fee_rate=Decimal("0.001"),
    )
    assert result.candles_tested == len(data)
    assert result.metrics.initial_cash == Decimal("1000")
    assert result.metrics.final_equity > 0
    assert result.metrics.max_drawdown_pct >= 0
    assert len(result.equity_curve) == len(data)
    assert any("next candle open" in item for item in result.assumptions)


def test_backtest_rejects_unsorted_candles():
    data = candles_from_closes([10, 9, 8, 7])
    with pytest.raises(ValueError, match="strictly ordered"):
        run_backtest([data[1], data[0], *data[2:]], SmaCrossStrategy(2, 3))


def test_backtest_rejects_mixed_instruments():
    data = candles_from_closes([10, 9, 8, 7])
    data[2] = data[2].model_copy(update={"instrument_id": "equity:AAPL", "symbol": "AAPL"})
    with pytest.raises(ValueError, match="one instrument"):
        run_backtest(data, SmaCrossStrategy(2, 3))


def test_backtest_requires_enough_data_and_valid_fees():
    data = candles_from_closes([10, 9])
    with pytest.raises(ValueError, match="At least three"):
        run_backtest(data, SmaCrossStrategy(2, 3))
    with pytest.raises(ValueError, match="fee_rate"):
        run_backtest(candles_from_closes([10, 9, 8]), SmaCrossStrategy(2, 3), fee_rate=Decimal("1"))
