"""Scenario replay of historical one-minute bars using the live paper engine."""
from datetime import timedelta
from decimal import Decimal as D

from hencro.domain.market_data import Candle, MarketDataStatus, Quote
from hencro.services.kraken_stream import BalancedTickStrategy
from hencro.services.leveraged_paper import FEE, LeveragedPaperEngine


def cost_filter_allows_entry(atr_fraction: float | None, spread_bps: int) -> bool:
    """Experimental gate: four ATR units must cover twice modeled round-trip fees and spread.

    This is a volatility/cost proxy, not a prediction of achievable returns.
    """
    if atr_fraction is None or not 0 <= spread_bps <= 25:
        return False
    return 4 * D(str(atr_fraction)) >= 2 * (2 * FEE + D(spread_bps) / D(10000))


def replay_balanced(candles: list[Candle], spread_bps: int = 5, *, cost_filtered: bool = False) -> dict:
    if len(candles) < 31:
        raise ValueError("At least 31 completed one-minute candles are required.")
    if not 0 <= spread_bps <= 25:
        raise ValueError("spread_bps must be between 0 and 25.")
    if any(c.instrument_id != "crypto:btc-eur" or c.interval != "1m" for c in candles):
        raise ValueError("Only BTC/EUR one-minute candles are supported.")
    if any(b.opened_at < a.closed_at for a, b in zip(candles, candles[1:])):
        raise ValueError("Overlapping, duplicate or unsorted candles.")
    if len({c.provider for c in candles}) != 1:
        raise ValueError("Use a single candle provider.")
    half_spread = D(spread_bps) / D(20000)
    scenarios = []
    for path in ("open-high-low-close", "open-low-high-close"):
        strategy = BalancedTickStrategy()
        engine = LeveragedPaperEngine()
        peaks = {a.leverage: a.balance for a in engine.accounts}
        drawdowns = {a.leverage: D(0) for a in engine.accounts}
        filtered_entry_quotes = 0
        wins = {a.leverage: 0 for a in engine.accounts}
        gross_profit = {a.leverage: D(0) for a in engine.accounts}
        gross_loss = {a.leverage: D(0) for a in engine.accounts}
        for c in candles:
            prices = (c.open, c.high, c.low, c.close) if path == "open-high-low-close" else (c.open, c.low, c.high, c.close)
            for price, seconds in zip(prices, (0, 15, 30, 59)):
                now = c.opened_at + timedelta(seconds=seconds)
                bid, ask = price * (1-half_spread), price * (1+half_spread)
                quote = Quote(instrument_id=c.instrument_id, symbol=c.symbol,
                              bid=bid, ask=ask, last=price, currency=c.currency,
                              provider="historical_scenario", observed_at=now,
                              received_at=now, status=MarketDataStatus.LIVE)
                signal, _ = strategy.evaluate(quote)
                before = [a.total_trades for a in engine.accounts]
                allowed = not cost_filtered or cost_filter_allows_entry(strategy.indicators.get("atr_fraction"), spread_bps)
                if signal in {"buy", "sell"} and not allowed:
                    filtered_entry_quotes += 1
                engine.step(signal, bid, ask, now, strategy.stop_fraction, entry_allowed=allowed)
                for a, old in zip(engine.accounts, before):
                    k = a.leverage
                    if a.total_trades > old:
                        pnl = D(a.trades[-1]["net_pnl_eur"])
                        wins[k] += int(pnl > 0)
                        gross_profit[k] += max(D(0), pnl)
                        gross_loss[k] += max(D(0), -pnl)
                    equity = a.balance + a._pnl(bid if a.position and a.position.side == "long" else ask)
                    peaks[k] = max(peaks[k], equity)
                    drawdowns[k] = max(drawdowns[k], (peaks[k]-equity)/peaks[k]*100)
        variants = []
        for a in engine.accounts:
            k = a.leverage
            snap = a.snapshot(engine.bid, engine.ask, include_diagnostics=False)
            variants.append({
                **snap,
                "net_return_pct": float(D(snap["equity_eur"]) - D(100)),
                "max_sampled_drawdown_pct": float(drawdowns[k]),
                "win_rate_pct": 100*wins[k]/a.total_trades if a.total_trades else None,
                "profit_factor": float(gross_profit[k]/gross_loss[k]) if gross_loss[k] else None,
                "winning_trades": wins[k],
            })
        scenarios.append({"assumed_intrabar_path": path, "filtered_signal_quotes": filtered_entry_quotes, "variants": variants})
    return {
        "paper_only": True, "model": "historical_ohlc_scenario_replay",
        "strategy_variant": "experimental_cost_filter" if cost_filtered else "baseline",
        "candles": len(candles), "provider": candles[0].provider,
        "from": candles[0].opened_at.isoformat(), "to": candles[-1].closed_at.isoformat(),
        "assumed_spread_bps": spread_bps, "scenarios": scenarios,
        "limitations": [
            "Synthetic intrabar timing and two possible OHLC paths, not historical tick data or guaranteed bounds.",
            "Constant assumed spread and illustrative fees; no funding or order-book slippage model.",
            "Open positions are marked at the final synthetic bid/ask, not forcibly closed.",
            "No live account or checkpoint is modified; past performance does not predict future returns.",
        ],
    }


def compare_cost_filter(candles: list[Candle], spread_bps: int = 5) -> dict:
    """Compare the same candles, fees, paths, risk limits and initial balances."""
    baseline = replay_balanced(candles, spread_bps)
    candidate = replay_balanced(candles, spread_bps, cost_filtered=True)
    return {
        "paper_only": True,
        "baseline": baseline,
        "candidate": candidate,
        "candidate_rule": "4 ATR >= 2 * (round-trip fee + assumed spread)",
        "note": "Experimental entry-only filter; not enabled on the live paper bot. Fewer trades are not evidence of profitability.",
    }
