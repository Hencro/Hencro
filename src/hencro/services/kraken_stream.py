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
    """EMA(9/21) trend with short momentum confirmation and spread guard."""

    def __init__(self) -> None:
        self.prices: deque[float] = deque(maxlen=80)
        self.last_signal: str = "hold"
        self.last_order_at: datetime | None = None

    def evaluate(self, quote: Quote) -> tuple[str, str]:
        if quote.last is None:
            return "hold", "No last-trade price in quote."
        if quote.bid is not None and quote.ask is not None:
            mid = (quote.bid + quote.ask) / 2
            spread = (quote.ask - quote.bid) / mid
            if spread > 0.0025:
                return "hold", "Spread guard: spread exceeds 0.25%."
        self.prices.append(float(quote.last))
        if len(self.prices) < 30:
            return "hold", f"Collecting live samples ({len(self.prices)}/30)."
        values = list(self.prices)
        ema9 = _ema(values, 9)
        ema21 = _ema(values, 21)
        momentum = values[-1] / values[-6] - 1
        if ema9 > ema21 and momentum > 0.0005:
            return "buy", "Balanced signal: EMA9 above EMA21 and positive short momentum."
        if ema9 < ema21 and momentum < -0.0005:
            return "sell", "Balanced signal: EMA9 below EMA21 and negative short momentum."
        return "hold", "Trend/momentum confirmation not aligned."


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
