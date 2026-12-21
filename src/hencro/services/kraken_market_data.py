from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from hencro.domain.market_data import Candle


KRAKEN_INTERVALS = {
    "1m": 1,
    "5m": 5,
    "15m": 15,
    "1h": 60,
    "4h": 240,
    "1d": 1440,
    "1w": 10080,
}


class KrakenMarketDataError(RuntimeError):
    """Raised when Kraken returns an invalid or unavailable market-data response."""


def fetch_kraken_ohlc(
    *,
    pair: str = "XBTEUR",
    interval: str = "1h",
    instrument_id: str = "crypto:btc-eur",
    now: datetime | None = None,
    timeout: float = 12.0,
) -> list[Candle]:
    """Fetch completed OHLC candles from Kraken's public API (no API key)."""
    if interval not in KRAKEN_INTERVALS:
        raise ValueError(f"Unsupported candle interval: {interval}")
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must include a timezone")

    query = urlencode({"pair": pair, "interval": KRAKEN_INTERVALS[interval]})
    request = Request(
        f"https://api.kraken.com/0/public/OHLC?{query}",
        headers={"User-Agent": "HENCRO-paper-trading/0.1"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise KrakenMarketDataError(f"Kraken market data request failed: {exc}") from exc

    errors = payload.get("error", [])
    if errors:
        raise KrakenMarketDataError("; ".join(str(error) for error in errors))
    result = payload.get("result")
    if not isinstance(result, dict):
        raise KrakenMarketDataError("Kraken response did not contain an OHLC result.")

    rows = next((value for key, value in result.items() if key != "last"), None)
    if not isinstance(rows, list):
        raise KrakenMarketDataError("Kraken response did not contain candle rows.")

    duration = timedelta(minutes=KRAKEN_INTERVALS[interval])
    received_at = now.astimezone(timezone.utc)
    candles: list[Candle] = []
    for row in rows:
        if not isinstance(row, list) or len(row) < 7:
            continue
        opened_at = datetime.fromtimestamp(float(row[0]), tz=timezone.utc)
        closed_at = opened_at + duration
        # Kraken's final OHLC row is the currently forming candle. Never store it.
        if closed_at > received_at:
            continue
        candles.append(Candle(
            instrument_id=instrument_id,
            symbol="BTC/EUR",
            interval=interval,
            open=Decimal(str(row[1])),
            high=Decimal(str(row[2])),
            low=Decimal(str(row[3])),
            close=Decimal(str(row[4])),
            volume=Decimal(str(row[6])),
            currency="EUR",
            provider="kraken",
            opened_at=opened_at,
            closed_at=closed_at,
        ))
    return candles
