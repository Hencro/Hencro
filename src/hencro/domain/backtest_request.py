from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class BacktestRequest(BaseModel):
    instrument_id: str = Field(min_length=1, max_length=80)
    interval: str = Field(pattern=r"^(1m|5m|15m|1h|4h|1d|1w)$")
    limit: int = Field(default=500, ge=3, le=100_000)
    initial_cash: Decimal = Field(default=Decimal("10000"), gt=0, le=Decimal("1000000000"))
    fee_rate: Decimal = Field(default=Decimal("0.001"), ge=0, lt=1)
    fast_period: int = Field(default=10, ge=2, le=500)
    slow_period: int = Field(default=30, ge=3, le=1000)

    @model_validator(mode="after")
    def validate_periods(self):
        if self.fast_period >= self.slow_period:
            raise ValueError("fast_period must be smaller than slow_period.")
        return self
