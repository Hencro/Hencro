from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from hencro.domain.market_data import Candle, MarketDataStatus, Quote
from hencro.services.market_data import classify_quote_freshness


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def make_quote(observed_at):
    return Quote(
        instrument_id="crypto:BTC-EUR",
        symbol="BTC/EUR",
        bid=Decimal("59999"),
        ask=Decimal("60001"),
        last=Decimal("60000"),
        currency="EUR",
        provider="test-provider",
        observed_at=observed_at,
        received_at=NOW,
    )


def test_quote_requires_timezone_aware_timestamps():
    with pytest.raises(ValidationError):
        make_quote(datetime(2026, 12, 21, 12, 0))


def test_quote_rejects_crossed_market():
    with pytest.raises(ValidationError):
        Quote(
            instrument_id="crypto:BTC-EUR",
            symbol="BTC/EUR",
            bid=Decimal("60100"),
            ask=Decimal("60000"),
            currency="EUR",
            provider="test-provider",
            observed_at=NOW,
            received_at=NOW,
        )


def test_quote_freshness_is_classified_by_source_timestamp():
    assert classify_quote_freshness(make_quote(NOW), now=NOW) is MarketDataStatus.LIVE
    assert classify_quote_freshness(
        make_quote(NOW - timedelta(minutes=2)), now=NOW
    ) is MarketDataStatus.DELAYED
    assert classify_quote_freshness(
        make_quote(NOW - timedelta(hours=1)), now=NOW
    ) is MarketDataStatus.STALE
    assert classify_quote_freshness(
        make_quote(NOW + timedelta(minutes=1)), now=NOW
    ) is MarketDataStatus.STALE


def test_candle_validates_ohlc_relationships():
    candle = Candle(
        instrument_id="equity:AAPL",
        symbol="AAPL",
        interval="1d",
        open=Decimal("100"),
        high=Decimal("110"),
        low=Decimal("95"),
        close=Decimal("105"),
        volume=Decimal("1234"),
        currency="USD",
        provider="test-provider",
        opened_at=NOW - timedelta(days=1),
        closed_at=NOW,
    )
    assert candle.close == Decimal("105")


def test_candle_rejects_invalid_high_low_range():
    with pytest.raises(ValidationError):
        Candle(
            instrument_id="equity:AAPL",
            symbol="AAPL",
            interval="1d",
            open=Decimal("100"),
            high=Decimal("99"),
            low=Decimal("95"),
            close=Decimal("98"),
            volume=Decimal("1234"),
            currency="USD",
            provider="test-provider",
            opened_at=NOW - timedelta(days=1),
            closed_at=NOW,
        )
