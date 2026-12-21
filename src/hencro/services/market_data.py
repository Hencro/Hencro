from datetime import datetime, timedelta, timezone
from typing import Protocol, Sequence

from hencro.domain.market_data import Candle, MarketDataStatus, Quote


class MarketDataProvider(Protocol):
    """Provider contract. Implementations must identify source and timestamps."""

    name: str

    def get_quote(self, instrument_id: str) -> Quote:
        ...

    def get_candles(
        self, instrument_id: str, interval: str, limit: int
    ) -> Sequence[Candle]:
        ...


def classify_quote_freshness(
    quote: Quote,
    *,
    now: datetime | None = None,
    live_threshold: timedelta = timedelta(seconds=15),
    delayed_threshold: timedelta = timedelta(minutes=15),
) -> MarketDataStatus:
    """Classify source age; future-dated or old quotes are never considered live."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Current time must include a timezone.")
    age = current - quote.observed_at
    if age < timedelta(seconds=0):
        return MarketDataStatus.STALE
    if age <= live_threshold:
        return MarketDataStatus.LIVE
    if age <= delayed_threshold:
        return MarketDataStatus.DELAYED
    return MarketDataStatus.STALE
