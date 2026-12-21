from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class BacktestTradeSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class BacktestTrade(BaseModel):
    side: BacktestTradeSide
    timestamp: datetime
    quantity: Decimal
    price: Decimal
    fee: Decimal
    cash_after: Decimal


class BacktestMetrics(BaseModel):
    initial_cash: Decimal
    final_equity: Decimal
    net_profit: Decimal
    total_return_pct: Decimal
    max_drawdown_pct: Decimal
    total_trades: int = Field(ge=0)
    winning_trades: int = Field(ge=0)
    losing_trades: int = Field(ge=0)
    win_rate_pct: Decimal


class BacktestResult(BaseModel):
    instrument_id: str
    symbol: str
    interval: str
    strategy: str
    candles_tested: int
    metrics: BacktestMetrics
    trades: list[BacktestTrade]
    equity_curve: list[tuple[datetime, Decimal]]
    assumptions: list[str]
