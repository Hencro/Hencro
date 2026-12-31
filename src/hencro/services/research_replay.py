"""Research-only comparison. Never reads or writes live paper accounts."""
from datetime import timedelta
from decimal import Decimal as D
from statistics import mean, pstdev

from hencro.domain.market_data import Candle, Quote, MarketDataStatus
from hencro.services.kraken_stream import BalancedTickStrategy
from hencro.services.leveraged_paper import Account

PROFILES = ("cash", "baseline", "trend_cost", "trend_trailing", "breakout", "mean_reversion")
FEE_BPS = (10, 26, 40)


def efficiency_ratio(closes: list[float], period: int = 20) -> float:
    window = closes[-(period + 1):]
    if len(window) < period + 1:
        return 0.0
    distance = sum(abs(b - a) for a, b in zip(window, window[1:]))
    return abs(window[-1] - window[0]) / distance if distance else 0.0


def tighten_trailing_stop(account: Account, bid: D, ask: D, distance: D) -> bool:
    """Only trail after +1 planned risk net of fees, and never loosen the stop.

    Called after processing the current quote, so the new stop acts on future quotes.
    """
    p = account.position
    if p is None or distance <= 0:
        return False
    mark = bid if p.side == "long" else ask
    if account._pnl(mark) < p.planned_loss:
        return False
    # Retain at least fee-adjusted break-even in the stop level, not a fill guarantee.
    f = account.fee_rate
    if p.side == "long":
        candidate = max(p.entry * (1 + f) / (1 - f), mark - distance)
        if p.stop < candidate < mark:
            p.stop = candidate
            return True
    else:
        candidate = min(p.entry * (1 - f) / (1 + f), mark + distance)
        if mark < candidate < p.stop:
            p.stop = candidate
            return True
    return False


def research_replay(candles: list[Candle], fee_bps: int = 26, spread_bps: int = 5) -> dict:
    if fee_bps not in FEE_BPS or not 0 <= spread_bps <= 25:
        raise ValueError("Unsupported fee or spread assumption.")
    if not 31 <= len(candles) <= 2880:
        raise ValueError("31 to 2880 completed minute candles required.")
    if any(c.instrument_id != "crypto:btc-eur" or c.interval != "1m" for c in candles):
        raise ValueError("Only BTC/EUR minute candles supported.")
    if len({c.provider for c in candles}) != 1 or any(b.opened_at < a.closed_at for a,b in zip(candles,candles[1:])):
        raise ValueError("Candles must have one provider and be ordered without overlap.")
    for c in candles:
        if c.closed_at - c.opened_at != timedelta(minutes=1) or not 0 < c.low <= min(c.open, c.close) <= max(c.open, c.close) <= c.high:
            raise ValueError("Invalid minute candle.")
    fee = D(fee_bps) / 10000
    half_spread = D(spread_bps) / 20000
    cost = 2 * fee + 2 * half_spread
    results = []
    for path in ("open-high-low-close", "open-low-high-close"):
        strategy = BalancedTickStrategy()
        accounts = {name: Account(2) for name in PROFILES}
        for account in accounts.values():
            account.fee_rate = fee
        peaks = {name: D(100) for name in PROFILES}
        drawdowns = {name: D(0) for name in PROFILES}
        fees = {name: D(0) for name in PROFILES}
        wins = {name: 0 for name in PROFILES}
        trail_updates = {name: 0 for name in PROFILES}
        original_distance = {}
        for c in candles:
            prices = (c.open,c.high,c.low,c.close) if path == "open-high-low-close" else (c.open,c.low,c.high,c.close)
            for price, seconds in zip(prices,(0,15,30,59)):
                now = c.opened_at + timedelta(seconds=seconds)
                bid, ask = price*(1-half_spread), price*(1+half_spread)
                quote = Quote(instrument_id=c.instrument_id,symbol=c.symbol,bid=bid,ask=ask,last=price,
                              currency=c.currency,provider="historical_scenario",observed_at=now,
                              received_at=now,status=MarketDataStatus.LIVE)
                baseline,_ = strategy.evaluate(quote)
                bars = list(strategy.bars)
                ind = strategy.indicators
                ready = len(bars) >= 30 and bool(ind)
                signals = {name: "hold" for name in PROFILES}
                allowed = {name: False for name in PROFILES}
                signals["baseline"] = baseline
                allowed["baseline"] = True
                if ready and 0.0001 <= ind["atr_fraction"] <= 0.01:
                    closes = [b[3] for b in bars]
                    er = efficiency_ratio(closes)
                    atr = ind["atr14_eur"]
                    # Heuristics: no forecasts or tuned historical thresholds.
                    trend_ok = er >= 0.35 and abs(ind["ema9"]-ind["ema21"]) >= atr * 0.5
                    cost_ok = 6 * D(str(ind["atr_fraction"])) >= D("1.5") * cost
                    for name in ("trend_cost","trend_trailing"):
                        signals[name] = baseline
                        allowed[name] = trend_ok and cost_ok
                    high, low = max(b[1] for b in bars[-20:]), min(b[2] for b in bars[-20:])
                    if float(price) > high:
                        signals["breakout"] = "buy"
                    elif float(price) < low:
                        signals["breakout"] = "sell"
                    allowed["breakout"] = cost_ok and er >= 0.25
                    avg, sigma = mean(closes[-20:]), pstdev(closes[-20:])
                    # Mean reversion needs room to the mean after modeled friction.
                    if sigma > 0 and er <= 0.25:
                        if float(price) < avg-2*sigma:
                            signals["mean_reversion"] = "buy"
                        elif float(price) > avg+2*sigma:
                            signals["mean_reversion"] = "sell"
                    allowed["mean_reversion"] = abs(D(str(avg))-price)/price >= 2*cost
                    p = accounts["mean_reversion"].position
                    if p:
                        # Return-to-mean exits, without reopening on the same tick.
                        signals["mean_reversion"] = (
                            "sell" if p.side == "long" and bid >= D(str(avg)) else
                            "buy" if p.side == "short" and ask <= D(str(avg)) else "hold")
                for name, account in accounts.items():
                    event = account.step(signals[name],bid,ask,now,strategy.stop_fraction,entry_allowed=allowed[name])
                    if event == "opened":
                        p = account.position
                        original_distance[name] = abs(p.entry-p.stop)
                    elif event:
                        t = account.trades[-1]
                        wins[name] += int(D(t["net_pnl_eur"]) > 0)
                        fees[name] += D(t["fees_eur"])
                    if name == "trend_trailing" and event is None and account.position:
                        trail_updates[name] += int(tighten_trailing_stop(account,bid,ask,original_distance[name]))
                    equity = account.balance + account._pnl(bid if account.position and account.position.side == "long" else ask)
                    peaks[name] = max(peaks[name],equity)
                    drawdowns[name] = max(drawdowns[name], (peaks[name]-equity)/peaks[name]*100)
        summaries = []
        for name, account in accounts.items():
            snap = account.snapshot(bid,ask,include_diagnostics=False)
            summaries.append({
                "strategy":name,"net_return_pct":float(D(snap["equity_eur"])-100),
                "closed_trades":account.total_trades,"winning_trades":wins[name],
                "closed_trade_fees_eur":float(fees[name]),"open_position":account.position is not None,
                "max_sampled_drawdown_pct":float(drawdowns[name]),"trailing_updates":trail_updates[name],
            })
        results.append({"path":path,"strategies":summaries})
    return {"paper_only":True,"candles":len(candles),"from":candles[0].opened_at.isoformat(),
            "to":candles[-1].closed_at.isoformat(),"fee_bps_per_side":fee_bps,"spread_bps":spread_bps,
            "scenarios":results,
            "limitations":["Illustrative rules and fees, not verified exchange costs.",
                           "Synthetic intrabar paths; no funding or slippage beyond fixed spread.",
                           "Open positions valued at final bid/ask including modeled fees.",
                           "No training or live account changes; no guarantee of future performance."]}
