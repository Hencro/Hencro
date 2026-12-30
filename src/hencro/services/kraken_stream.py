"""Kraken WebSocket v2 ticker feed and balanced BTC/EUR paper signal engine."""
import asyncio
import json
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal
from typing import Awaitable, Callable

import websockets

from hencro.domain.market_data import MarketDataStatus, Quote
from hencro.services.market_data import classify_quote_freshness

KRAKEN_WS_URL = "wss://ws.kraken.com/v2"
INSTRUMENT_ID = "crypto:btc-eur"


class BalancedTickStrategy:
    """Evaluate every quote using completed, ticker-derived one-minute OHLC bars.

    These are sampled ticker bars, not official exchange OHLC candles.
    Gaps reset the warmup instead of fabricating prices.
    """

    def __init__(self) -> None:
        self.prices: deque[float] = deque(maxlen=80)
        self.bars: deque[tuple[float, float, float, float]] = deque(maxlen=120)
        self.bucket: int | None = None
        self.current: list[float] | None = None
        self.last_signal: str = "hold"
        self.last_order_at: datetime | None = None
        self.stop_fraction = Decimal("0.005")
        self.indicators: dict = {}

    def reset(self) -> None:
        self.__init__()

    def evaluate(self, quote: Quote) -> tuple[str, str]:
        if quote.last is None:
            return "hold", "No last-trade price in quote."
        if quote.bid is None or quote.ask is None:
            return "hold", "Missing bid/ask."
        mid = (quote.bid + quote.ask) / 2
        spread = (quote.ask - quote.bid) / mid
        price = float(quote.last)
        bucket = int(quote.observed_at.timestamp()) // 60
        if self.bucket is not None and bucket < self.bucket:
            return "hold", "Out-of-order quote."
        if self.bucket is None or bucket > self.bucket + 1:
            self.bars.clear()
            self.current = [price] * 4
            self.bucket = bucket
            self.indicators = {}
        elif bucket > self.bucket:
            self.bars.append(tuple(self.current))
            self.current = [price] * 4
            self.bucket = bucket
        else:
            self.current[1] = max(self.current[1], price)
            self.current[2] = min(self.current[2], price)
            self.current[3] = price
        if spread > Decimal("0.0025"):
            return "hold", "Spread guard: spread exceeds 0.25%."
        if len(self.bars) < 30:
            return "hold", f"Collecting completed minute bars ({len(self.bars)}/30)."
        bars = list(self.bars)
        closes = [bar[3] for bar in bars]
        ema9 = _ema(closes, 9)
        ema21 = _ema(closes, 21)
        changes = [b - a for a, b in zip(closes, closes[1:])]
        gains = [max(0.0, x) for x in changes]
        losses = [max(0.0, -x) for x in changes]
        gain, loss = _wilder(gains, 14), _wilder(losses, 14)
        rsi = 50.0 if gain == loss == 0 else 100.0 if loss == 0 else 100 - 100 / (1 + gain / loss)
        true_ranges = [max(high-low, abs(high-prev[3]), abs(low-prev[3]))
                       for prev, (_, high, low, _) in zip(bars, bars[1:])]
        atr = _wilder(true_ranges, 14)
        volatility = atr / closes[-1]
        self.stop_fraction = Decimal(str(min(0.02, max(0.003, 2 * volatility))))
        momentum = price / closes[-5] - 1
        self.indicators = {"ema9": ema9, "ema21": ema21, "rsi14": rsi,
                           "atr14_eur": atr, "atr_fraction": volatility,
                           "stop_fraction": float(self.stop_fraction),
                           "completed_minute_bars": len(bars)}
        if not 0.0001 <= volatility <= 0.01:
            return "hold", "Volatility outside configured range."
        if ema9 > ema21 and momentum > 0.0005 and 50 < rsi < 70:
            return "buy", "EMA trend, momentum and RSI agree."
        if ema9 < ema21 and momentum < -0.0005 and 30 < rsi < 50:
            return "sell", "EMA trend, momentum and RSI agree."
        return "hold", "Trend, momentum and RSI confirmation not aligned."


def _wilder(values: list[float], period: int) -> float:
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = (result * (period - 1) + value) / period
    return result


def _ema(values: list[float], period: int) -> float:
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


async def stream_kraken_btc_eur(
    on_quote: Callable[[Quote], Awaitable[None]],
    stop_event: asyncio.Event,
) -> None:
    """Reconnect continuously and forward Kraken public ticker updates."""
    while not stop_event.is_set():
        try:
            async with websockets.connect(
                KRAKEN_WS_URL, ping_interval=20, ping_timeout=20, close_timeout=5
            ) as socket:
                await socket.send(json.dumps({
                    "method": "subscribe",
                    "params": {"channel": "ticker", "symbol": ["BTC/EUR"], "snapshot": True},
                }))
                while not stop_event.is_set():
                    try:
                        raw = await asyncio.wait_for(socket.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        continue
                    payload = json.loads(raw)
                    if payload.get("channel") != "ticker" or not payload.get("data"):
                        continue
                    data = payload["data"][0]
                    now = datetime.now(timezone.utc)
                    observed = _parse_timestamp(data.get("timestamp"), now)
                    quote = Quote(
                        instrument_id=INSTRUMENT_ID,
                        symbol="BTC/EUR",
                        bid=Decimal(str(data["bid"])) if data.get("bid") is not None else None,
                        ask=Decimal(str(data["ask"])) if data.get("ask") is not None else None,
                        last=Decimal(str(data["last"])) if data.get("last") is not None else None,
                        currency="EUR",
                        provider="kraken_ws_v2",
                        observed_at=observed,
                        received_at=now,
                        status=MarketDataStatus.LIVE,
                    )
                    quote.status = classify_quote_freshness(quote, now=now)
                    await on_quote(quote)
        except asyncio.CancelledError:
            raise
        except Exception:
            # Back off before reconnecting; never spin on a failed connection.
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                pass


def _parse_timestamp(value: str | None, fallback: datetime) -> datetime:
    if not value:
        return fallback
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return fallback
