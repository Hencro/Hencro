from datetime import datetime, timezone
from decimal import Decimal

from hencro.domain.market_data import Quote
from hencro.services.kraken_stream import BalancedTickStrategy


def make_quote(price: float) -> Quote:
    return Quote(
        instrument_id="crypto:btc-eur",
        symbol="BTC/EUR",
        bid=Decimal(str(price - 1)),
        ask=Decimal(str(price + 1)),
        last=Decimal(str(price)),
        currency="EUR",
        provider="test",
        observed_at=datetime.now(timezone.utc),
        received_at=datetime.now(timezone.utc),
    )


def test_balanced_strategy_waits_for_warmup():
    strategy = BalancedTickStrategy()
    signal, reason = strategy.evaluate(make_quote(50000))
    assert signal == "hold"
    assert "Collecting" in reason


def test_balanced_strategy_blocks_wide_spread():
    strategy = BalancedTickStrategy()
    quote = make_quote(50000)
    quote.bid = Decimal("49000")
    quote.ask = Decimal("51000")
    signal, reason = strategy.evaluate(quote)
    assert signal == "hold"
    assert "spread" in reason.lower()


def test_minute_indicators_and_gap_reset():
    from datetime import timedelta

    strategy = BalancedTickStrategy()
    start = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    for i in range(31):
        quote = make_quote(50000 + i * 10 + (30 if i % 2 else 0))
        quote.observed_at = start + timedelta(minutes=i)
        strategy.evaluate(quote)
    assert len(strategy.bars) == 30
    assert 0 <= strategy.indicators["rsi14"] <= 100
    assert strategy.indicators["atr14_eur"] > 0
    assert Decimal("0.003") <= strategy.stop_fraction <= Decimal("0.02")
    quote = make_quote(50300)
    quote.observed_at = start + timedelta(minutes=35)
    signal, reason = strategy.evaluate(quote)
    assert signal == "hold"
    assert "Collecting" in reason
    assert len(strategy.bars) == 0
