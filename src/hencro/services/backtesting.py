from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, Sequence

from hencro.domain.backtesting import (
    BacktestMetrics,
    BacktestResult,
    BacktestTrade,
    BacktestTradeSide,
)
from hencro.domain.market_data import Candle


D = Decimal


class Strategy(Protocol):
    name: str

    def signal(self, closes: Sequence[Decimal], index: int) -> str:
        """Return buy, sell, or hold using data available through index."""
        ...


@dataclass(frozen=True)
class SmaCrossStrategy:
    fast_period: int = 10
    slow_period: int = 30
    name: str = "sma_crossover"

    def __post_init__(self):
        if self.fast_period < 2 or self.slow_period <= self.fast_period:
            raise ValueError("SMA periods must satisfy 2 <= fast_period < slow_period.")

    @staticmethod
    def _average(values: Sequence[Decimal]) -> Decimal:
        return sum(values, D("0")) / D(len(values))

    def signal(self, closes: Sequence[Decimal], index: int) -> str:
        if index < self.slow_period:
            return "hold"
        fast = self._average(closes[index - self.fast_period + 1:index + 1])
        slow = self._average(closes[index - self.slow_period + 1:index + 1])
        previous_fast = self._average(
            closes[index - self.fast_period:index]
        )
        previous_slow = self._average(
            closes[index - self.slow_period:index]
        )
        if previous_fast <= previous_slow and fast > slow:
            return "buy"
        if previous_fast >= previous_slow and fast < slow:
            return "sell"
        return "hold"


def run_backtest(
    candles: Sequence[Candle],
    strategy: Strategy,
    *,
    initial_cash: Decimal = D("10000"),
    fee_rate: Decimal = D("0.001"),
) -> BacktestResult:
    """Long-only, single-instrument backtest; signals execute at next candle open."""
    if initial_cash <= 0:
        raise ValueError("initial_cash must be positive.")
    if fee_rate < 0 or fee_rate >= 1:
        raise ValueError("fee_rate must be in the range [0, 1).")
    if len(candles) < 3:
        raise ValueError("At least three candles are required.")
    ordered = list(candles)
    if any(
        ordered[i].opened_at >= ordered[i + 1].opened_at
        for i in range(len(ordered) - 1)
    ):
        raise ValueError("Candles must be strictly ordered by opening time.")
    instrument_ids = {c.instrument_id for c in ordered}
    symbols = {c.symbol for c in ordered}
    intervals = {c.interval for c in ordered}
    if len(instrument_ids) != 1 or len(symbols) != 1 or len(intervals) != 1:
        raise ValueError("A backtest must contain one instrument and one interval.")

    cash = initial_cash
    quantity = D("0")
    entry_cost = D("0")
    trades: list[BacktestTrade] = []
    equity_curve: list[tuple] = [(ordered[0].closed_at, initial_cash)]
    closed_trade_results: list[Decimal] = []
    peak_equity = initial_cash
    max_drawdown = D("0")
    closes = [c.close for c in ordered]

    # The signal on candle i is acted on at candle i+1 open, avoiding look-ahead.
    for index in range(len(ordered) - 1):
        candle = ordered[index]
        next_candle = ordered[index + 1]
        signal = strategy.signal(closes, index)

        if signal == "buy" and quantity == 0:
            execution_price = next_candle.open
            fee = cash * fee_rate
            spendable = cash - fee
            quantity = spendable / execution_price
            if quantity > 0:
                entry_cost = cash
                cash = D("0")
                trades.append(BacktestTrade(
                    side=BacktestTradeSide.BUY,
                    timestamp=next_candle.opened_at,
                    quantity=quantity,
                    price=execution_price,
                    fee=fee,
                    cash_after=cash,
                ))
        elif signal == "sell" and quantity > 0:
            execution_price = next_candle.open
            gross = quantity * execution_price
            fee = gross * fee_rate
            cash = gross - fee
            closed_trade_results.append(cash - entry_cost)
            trades.append(BacktestTrade(
                side=BacktestTradeSide.SELL,
                timestamp=next_candle.opened_at,
                quantity=quantity,
                price=execution_price,
                fee=fee,
                cash_after=cash,
            ))
            quantity = D("0")
            entry_cost = D("0")

        marked_equity = cash + quantity * next_candle.close
        equity_curve.append((next_candle.closed_at, marked_equity))
        peak_equity = max(peak_equity, marked_equity)
        drawdown = (peak_equity - marked_equity) / peak_equity * D("100")
        max_drawdown = max(max_drawdown, drawdown)

    last = ordered[-1]
    final_equity = cash + quantity * last.close
    equity_curve[-1] = (last.closed_at, final_equity)
    peak_equity = max(peak_equity, final_equity)
    if peak_equity > 0:
        max_drawdown = max(
            max_drawdown,
            (peak_equity - final_equity) / peak_equity * D("100"),
        )

    # An open position is marked to market, not silently counted as a winning trade.
    wins = sum(1 for result in closed_trade_results if result > 0)
    losses = sum(1 for result in closed_trade_results if result < 0)
    closed_count = len(closed_trade_results)
    net_profit = final_equity - initial_cash
    total_return = net_profit / initial_cash * D("100")
    win_rate = D(wins) / D(closed_count) * D("100") if closed_count else D("0")

    metrics = BacktestMetrics(
        initial_cash=initial_cash,
        final_equity=final_equity,
        net_profit=net_profit,
        total_return_pct=total_return,
        max_drawdown_pct=max_drawdown,
        total_trades=len(trades),
        winning_trades=wins,
        losing_trades=losses,
        win_rate_pct=win_rate,
    )
    return BacktestResult(
        instrument_id=ordered[0].instrument_id,
        symbol=ordered[0].symbol,
        interval=ordered[0].interval,
        strategy=strategy.name,
        candles_tested=len(ordered),
        metrics=metrics,
        trades=trades,
        equity_curve=equity_curve,
        assumptions=[
            "Long-only; no leverage, short selling, or borrowed funds.",
            "Signals use candle closes and execute at the next candle open.",
            "A constant fee rate is applied to each simulated fill.",
            "No slippage, spread, taxes, or market impact are modeled.",
            "Open positions are valued at the final candle close.",
        ],
    )
