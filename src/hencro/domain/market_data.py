from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class MarketDataStatus(StrEnum):
    LIVE = "live"
    DELAYED = "delayed"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


class Quote(BaseModel):
    """Normalized market quote. Prices must come from a named data provider."""

    instrument_id: str = Field(min_length=1, max_length=80)
    symbol: str = Field(min_length=1, max_length=30)
    bid: Decimal | None = Field(default=None, gt=0)
    ask: Decimal | None = Field(default=None, gt=0)
    last: Decimal | None = Field(default=None, gt=0)
    currency: str = Field(min_length=3, max_length=3)
    provider: str = Field(min_length=1, max_length=80)
    observed_at: datetime
    received_at: datetime
    status: MarketDataStatus = MarketDataStatus.UNAVAILABLE

    @model_validator(mode="after")
    def validate_prices_and_timestamps(self):
        if self.bid is None and self.ask is None and self.last is None:
            raise ValueError("At least one of bid, ask, or last must be provided.")
        if self.bid is not None and self.ask is not None and self.bid > self.ask:
            raise ValueError("Bid cannot be greater than ask.")
        if self.observed_at.tzinfo is None or self.received_at.tzinfo is None:
            raise ValueError("Market data timestamps must include a timezone.")
        return self


class Candle(BaseModel):
    """Normalized OHLCV candle with explicit interval and source timestamps."""

    instrument_id: str = Field(min_length=1, max_length=80)
    symbol: str = Field(min_length=1, max_length=30)
    interval: str = Field(pattern=r"^(1m|5m|15m|1h|4h|1d|1w)$")
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: Decimal = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)
    provider: str = Field(min_length=1, max_length=80)
    opened_at: datetime
    closed_at: datetime

    @model_validator(mode="after")
    def validate_ohlc_and_timestamps(self):
        if not (self.low <= self.open <= self.high and self.low <= self.close <= self.high):
            raise ValueError("OHLC values must remain within the candle low/high range.")
        if self.opened_at.tzinfo is None or self.closed_at.tzinfo is None:
            raise ValueError("Candle timestamps must include a timezone.")
        if self.closed_at <= self.opened_at:
            raise ValueError("Candle close time must be after open time.")
        return self
