from datetime import datetime
from pydantic import BaseModel, Field


class BotTickRequest(BaseModel):
    instrument_id: str = Field(default="crypto:btc-eur", min_length=3, max_length=80)
    interval: str = Field(default="1h", pattern=r"^(1m|5m|15m|1h|4h|1d|1w)$")
    fast_period: int = Field(default=5, ge=2, le=100)
    slow_period: int = Field(default=20, ge=3, le=200)
    order_budget_eur: float = Field(default=50, gt=0, le=100)


class BotActivity(BaseModel):
    timestamp: datetime
    event: str
    signal: str | None = None
    message: str


class BotRuntimeState(BaseModel):
    running: bool = False
    environment: str = "paper"
    strategy: str = "sma_crossover"
    interval: str = "1h"
    last_check_at: datetime | None = None
    next_check_at: datetime | None = None
    last_processed_candle: str | None = None
    last_signal: str = "hold"
    last_message: str = "Bot is stopped."
    simulated_orders: int = 0
    activity: list[BotActivity] = Field(default_factory=list)
