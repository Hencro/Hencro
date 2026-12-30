"""Independent, simulated BTC/EUR margin accounts. No broker integration."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal as D

ZERO = D("0")
INITIAL = D("100")
RISK = D("0.005")
STOP = D("0.005")
FEE = D("0.0026")  # illustrative per-side fee, not a Kraken fee quote
DAILY_LIMIT = D("0.02")
COOLDOWN = 60


@dataclass
class Position:
    side: str
    entry: D
    quantity: D
    margin: D
    stop: D
    target: D
    planned_loss: D


@dataclass
class Account:
    leverage: int
    balance: D = INITIAL
    position: Position | None = None
    last_close: datetime | None = None
    day: str = ""
    day_start: D = INITIAL
    day_losses: D = ZERO
    trades: list[dict] = field(default_factory=list)
    total_trades: int = 0

    def _pnl(self, price: D) -> D:
        p = self.position
        if p is None:
            return ZERO
        direction = D(1) if p.side == "long" else D(-1)
        return direction * (price - p.entry) * p.quantity - FEE * (price + p.entry) * p.quantity

    def step(self, signal: str, bid: D, ask: D, now: datetime) -> str | None:
        if not (ZERO < bid <= ask):
            return None
        day = now.astimezone(timezone.utc).date().isoformat()
        if day != self.day:
            self.day = day
            self.day_start = self.balance
            self.day_losses = ZERO
        p = self.position
        if p:
            price = bid if p.side == "long" else ask
            pnl = self._pnl(price)
            stopped = price <= p.stop if p.side == "long" else price >= p.stop
            target = price >= p.target if p.side == "long" else price <= p.target
            reverse = signal == ("sell" if p.side == "long" else "buy")
            reason = ("margin_exhausted" if pnl <= -p.margin else
                      "stop_loss" if stopped else "take_profit" if target else
                      "reverse_signal" if reverse else None)
            if reason:
                previous = self.balance
                self.balance = max(ZERO, self.balance + pnl)
                realized = self.balance - previous
                self.day_losses += max(ZERO, -realized)
                self.total_trades += 1
                self.trades.append({
                    "side": p.side, "entry": str(p.entry), "exit": str(price),
                    "quantity": str(p.quantity), "net_pnl_eur": str(realized),
                    "model_pnl_before_balance_floor_eur": str(pnl),
                    "reason": reason, "closed_at": now.isoformat(),
                })
                self.trades = self.trades[-100:]
                self.position = None
                self.last_close = now
                return reason
            return None
        if signal not in {"buy", "sell"} or self.balance <= ZERO:
            return None
        if self.last_close and (now - self.last_close).total_seconds() < COOLDOWN:
            return None
        if (ask - bid) / ((ask + bid) / 2) > D("0.0025"):
            return None
        remaining = self.day_start * DAILY_LIMIT - self.day_losses
        budget = min(INITIAL * RISK, self.balance * RISK, remaining)
        if budget <= ZERO:
            return None
        long = signal == "buy"
        entry = ask if long else bid
        stop = entry * (1 - STOP if long else 1 + STOP)
        # Risk includes both entry and estimated stop-exit fees.
        loss_per_unit = abs(entry - stop) + FEE * (entry + stop)
        leverage = D(self.leverage)
        quantity = min(budget / loss_per_unit,
                       self.balance / (entry / leverage + FEE * (entry + stop)))
        if quantity <= ZERO:
            return None
        # Target models net reward of twice planned stop risk after fees.
        reward_per_unit = D(2) * loss_per_unit
        target = ((entry * (1 + FEE) + reward_per_unit) / (1 - FEE)
                  if long else
                  (entry * (1 - FEE) - reward_per_unit) / (1 + FEE))
        if target <= ZERO:
            return None
        self.position = Position("long" if long else "short", entry, quantity,
                                 entry * quantity / leverage, stop, target,
                                 quantity * loss_per_unit)
        return "opened"

    def snapshot(self, bid: D | None = None, ask: D | None = None) -> dict:
        p = self.position
        mark = (bid if p and p.side == "long" else ask) if p else None
        pnl = self._pnl(mark) if mark is not None else None
        return {
            "leverage": self.leverage, "balance_eur": str(self.balance),
            "equity_eur": str(self.balance + pnl) if pnl is not None else
                          (str(self.balance) if p is None else None),
            "day_realized_losses_eur": str(self.day_losses),
            "closed_trades": self.total_trades,
            "position": None if p is None else {
                "side": p.side, "entry": str(p.entry), "quantity": str(p.quantity),
                "margin_eur": str(p.margin), "stop": str(p.stop),
                "target": str(p.target), "planned_loss_eur": str(p.planned_loss),
                "unrealized_net_pnl_eur": str(pnl) if pnl is not None else None,
            },
            "recent_trades": self.trades[-20:],
        }


class LeveragedPaperEngine:
    def __init__(self) -> None:
        self.accounts = [Account(n) for n in (2, 3, 5)]
        self.bid: D | None = None
        self.ask: D | None = None

    def step(self, signal: str, bid: D, ask: D, now: datetime) -> list[dict]:
        self.bid, self.ask = bid, ask
        events = []
        for account in self.accounts:
            event = account.step(signal, bid, ask, now)
            if event:
                events.append({"leverage": account.leverage, "event": event})
        return events

    def snapshot(self) -> dict:
        return {
            "paper_only": True, "starting_capital_per_variant_eur": 100,
            "risk_per_trade_pct": 0.5, "max_planned_risk_eur": 0.5,
            "fee_per_side_pct_assumption": 0.26, "stop_distance_pct": 0.5,
            "daily_realized_loss_entry_limit_pct": 2, "cooldown_seconds": 60,
            "limitations": [
                "In-memory simulation; no persistence or funding charges yet.",
                "Stops execute at observed bid/ask; gaps can exceed planned risk.",
                "Margin exhaustion is a simplified model, not exchange liquidation.",
                "Equal risk sizing can produce equal notional across leverages.",
                "Stopping the bot suspends quote processing and protective exits.",
            ],
            "variants": [a.snapshot(self.bid, self.ask) for a in self.accounts],
        }
