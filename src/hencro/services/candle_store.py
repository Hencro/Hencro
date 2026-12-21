import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from hencro.domain.market_data import Candle


class CandleStore:
    """Small SQLite-backed store for normalized historical candles."""

    def __init__(self, database_path: str | Path = "hencro_market_data.sqlite3") -> None:
        self.database_path = str(database_path)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS candles (
                    instrument_id TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    open TEXT NOT NULL,
                    high TEXT NOT NULL,
                    low TEXT NOT NULL,
                    close TEXT NOT NULL,
                    volume TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    closed_at TEXT NOT NULL,
                    PRIMARY KEY (instrument_id, interval, opened_at, provider)
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_candles_lookup
                ON candles (instrument_id, interval, opened_at)
                """
            )

    def save(self, candle: Candle) -> None:
        """Insert or replace a candle from the same provider and time bucket."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candles (
                    instrument_id, interval, opened_at, symbol, open, high, low,
                    close, volume, currency, provider, closed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(instrument_id, interval, opened_at, provider)
                DO UPDATE SET
                    symbol=excluded.symbol, open=excluded.open, high=excluded.high,
                    low=excluded.low, close=excluded.close, volume=excluded.volume,
                    currency=excluded.currency, closed_at=excluded.closed_at
                """,
                (
                    candle.instrument_id,
                    candle.interval,
                    candle.opened_at.astimezone(timezone.utc).isoformat(),
                    candle.symbol,
                    str(candle.open),
                    str(candle.high),
                    str(candle.low),
                    str(candle.close),
                    str(candle.volume),
                    candle.currency,
                    candle.provider,
                    candle.closed_at.astimezone(timezone.utc).isoformat(),
                ),
            )

    def get(
        self,
        instrument_id: str,
        interval: str,
        *,
        limit: int = 500,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Candle]:
        if limit < 1 or limit > 100_000:
            raise ValueError("limit must be between 1 and 100000")
        clauses = ["instrument_id = ?", "interval = ?"]
        parameters: list[object] = [instrument_id, interval]
        if start is not None:
            if start.tzinfo is None:
                raise ValueError("start must include a timezone")
            clauses.append("opened_at >= ?")
            parameters.append(start.astimezone(timezone.utc).isoformat())
        if end is not None:
            if end.tzinfo is None:
                raise ValueError("end must include a timezone")
            clauses.append("opened_at <= ?")
            parameters.append(end.astimezone(timezone.utc).isoformat())
        parameters.append(limit)

        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM candles
                WHERE {" AND ".join(clauses)}
                ORDER BY opened_at DESC
                LIMIT ?
                """,
                parameters,
            ).fetchall()

        candles = [
            Candle(
                instrument_id=row["instrument_id"],
                interval=row["interval"],
                opened_at=datetime.fromisoformat(row["opened_at"]),
                symbol=row["symbol"],
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                volume=Decimal(row["volume"]),
                currency=row["currency"],
                provider=row["provider"],
                closed_at=datetime.fromisoformat(row["closed_at"]),
            )
            for row in rows
        ]
        return list(reversed(candles))
