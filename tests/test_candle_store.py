from datetime import datetime, timedelta, timezone
from decimal import Decimal

from hencro.domain.market_data import Candle
from hencro.services.candle_store import CandleStore


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def make_candle(opened_at=NOW - timedelta(hours=1), close="105"):
    return Candle(
        instrument_id="equity:AAPL",
        symbol="AAPL",
        interval="1h",
        open=Decimal("100"),
        high=Decimal("110"),
        low=Decimal("95"),
        close=Decimal(close),
        volume=Decimal("1234"),
        currency="USD",
        provider="test-provider",
        opened_at=opened_at,
        closed_at=opened_at + timedelta(hours=1),
    )


def test_candles_are_saved_and_loaded_in_time_order(tmp_path):
    store = CandleStore(tmp_path / "market.sqlite3")
    older = make_candle(NOW - timedelta(hours=2))
    newer = make_candle(NOW - timedelta(hours=1), "107")

    store.save(newer)
    store.save(older)

    result = store.get("equity:AAPL", "1h")
    assert [item.opened_at for item in result] == [older.opened_at, newer.opened_at]
    assert result[1].close == Decimal("107")


def test_same_provider_candle_is_updated_not_duplicated(tmp_path):
    store = CandleStore(tmp_path / "market.sqlite3")
    candle = make_candle()
    store.save(candle)
    store.save(make_candle(close="108"))

    result = store.get("equity:AAPL", "1h")
    assert len(result) == 1
    assert result[0].close == Decimal("108")


def test_candle_store_filters_date_range_and_limit(tmp_path):
    store = CandleStore(tmp_path / "market.sqlite3")
    for hours_ago in (3, 2, 1):
        opened_at = NOW - timedelta(hours=hours_ago)
        store.save(make_candle(opened_at))

    result = store.get(
        "equity:AAPL",
        "1h",
        start=NOW - timedelta(hours=2),
        limit=1,
    )
    assert len(result) == 1
    assert result[0].opened_at == NOW - timedelta(hours=1)
