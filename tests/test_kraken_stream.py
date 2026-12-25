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
