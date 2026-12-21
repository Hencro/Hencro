from enum import StrEnum
from pydantic import BaseModel, Field


class TradingMode(StrEnum):
    ASSISTED = "assisted"
    AUTOMATIC = "automatic"


class Environment(StrEnum):
    PAPER = "paper"
    LIVE = "live"


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class ModeSettings(BaseModel):
    mode: TradingMode = TradingMode.ASSISTED
    environment: Environment = Environment.PAPER


class OrderProposal(BaseModel):
    symbol: str = Field(min_length=3, max_length=30, examples=["BTC/EUR"])
    side: OrderSide
    quantity: float = Field(gt=0, le=1_000_000)
    reference_price: float = Field(gt=0)
    rationale: str = Field(default="", max_length=500)


class RiskLimits(BaseModel):
    max_order_eur: float = Field(default=100, gt=0, le=100_000)
    max_daily_loss_eur: float = Field(default=50, gt=0, le=100_000)


class OrderResult(BaseModel):
    id: str
    status: str
    mode: TradingMode
    environment: Environment
    symbol: str
    side: OrderSide
    quantity: float
    estimated_value_eur: float
    message: str
