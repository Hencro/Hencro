from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from hencro.domain.market_data import Candle
from hencro.services.backtesting import SmaCrossStrategy


@dataclass(frozen=True)
class BotSignal:
    signal: str
    instrument_id: str
    symbol: str
    interval: str
    candle_opened_at: str
    reference_price: Decimal
    provider: str


def evaluate_latest_candle(
    candles: Sequence[Candle],
    *,
    fast_period: int = 5,
    slow_period: int = 20,
) -> BotSignal | None:
    """Evaluate one completed-candle SMA signal; never fabricates market data."""
    if fast_period < 2 or slow_period <= fast_period:
        raise ValueError("SMA periods must satisfy 2 <= fast_period < slow_period.")
    if len(candles) < slow_period + 1:
        return None

    ordered = list(candles)
    if any(
        ordered[index].opened_at >= ordered[index + 1].opened_at
        for index in range(len(ordered) - 1)
    ):
        raise ValueError("Candles must be strictly ordered by opening time.")
    if len({c.instrument_id for c in ordered}) != 1:
        raise ValueError("Bot tick requires candles for exactly one instrument.")
    if len({c.interval for c in ordered}) != 1:
        raise ValueError("Bot tick requires candles for exactly one interval.")

    strategy = SmaCrossStrategy(fast_period=fast_period, slow_period=slow_period)
    index = len(ordered) - 1
    closes = [c.close for c in ordered]
    candle = ordered[index]
    return BotSignal(
        signal=strategy.signal(closes, index),
        instrument_id=candle.instrument_id,
        symbol=candle.symbol,
        interval=candle.interval,
        candle_opened_at=candle.opened_at.isoformat(),
        reference_price=candle.close,
        provider=candle.provider,
    )
