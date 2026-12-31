"""Independent, simulated BTC/EUR margin accounts. No broker integration."""
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from decimal import Decimal as D
from typing import ClassVar

from hencro.services.paper_state_store import PaperStateStore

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
    opened_at: str | None = None


@dataclass
class Account:
    fee_rate: ClassVar[D] = FEE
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
        return direction * (price - p.entry) * p.quantity - self.fee_rate * (price + p.entry) * p.quantity

    def step(self, signal: str, bid: D, ask: D, now: datetime, stop_fraction: D = STOP, *, entry_allowed: bool = True, cooldown_seconds: int = COOLDOWN) -> str | None:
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
                    "opened_at": p.opened_at, "fees_eur": str(self.fee_rate * (price + p.entry) * p.quantity),
                    "balance_after_eur": str(self.balance),
                    "notional_eur": str(p.entry * p.quantity), "margin_eur": str(p.margin),
                    "planned_loss_eur": str(p.planned_loss),
                })
                self.trades = self.trades[-100:]
                self.position = None
                self.last_close = now
                return reason
            return None
        if not entry_allowed or signal not in {"buy", "sell"} or self.balance <= ZERO:
            return None
        if self.last_close and (now - self.last_close).total_seconds() < cooldown_seconds:
            return None
        if (ask - bid) / ((ask + bid) / 2) > D("0.0025"):
            return None
        remaining = self.day_start * DAILY_LIMIT - self.day_losses
        budget = min(INITIAL * RISK, self.balance * RISK, remaining)
        if budget <= ZERO:
            return None
        long = signal == "buy"
        entry = ask if long else bid
        if not stop_fraction.is_finite() or not D("0.003") <= stop_fraction <= D("0.02"):
            return None
        stop = entry * (1 - stop_fraction if long else 1 + stop_fraction)
        # Risk includes both entry and estimated stop-exit fees.
        loss_per_unit = abs(entry - stop) + self.fee_rate * (entry + stop)
        leverage = D(self.leverage)
        quantity = min(budget / loss_per_unit,
                       self.balance / (entry / leverage + self.fee_rate * (entry + stop)))
        if quantity <= ZERO:
            return None
        # Target models net reward of twice planned stop risk after fees.
        reward_per_unit = D(2) * loss_per_unit
        target = ((entry * (1 + self.fee_rate) + reward_per_unit) / (1 - self.fee_rate)
                  if long else
                  (entry * (1 - self.fee_rate) - reward_per_unit) / (1 + self.fee_rate))
        if target <= ZERO:
            return None
        self.position = Position("long" if long else "short", entry, quantity,
                                 entry * quantity / leverage, stop, target,
                                 quantity * loss_per_unit, now.isoformat())
        return "opened"

    def diagnostics(self) -> dict:
        # Exact results for the retained closed trades only, not lifetime statistics.
        pnls = [D(t["net_pnl_eur"]) for t in self.trades]
        known_fees = [D(t["fees_eur"]) for t in self.trades if t.get("fees_eur") is not None]
        wins = [p for p in pnls if p > ZERO]
        losses = [p for p in pnls if p < ZERO]
        reasons: dict[str, int] = {}
        for trade in self.trades:
            reason = trade.get("reason", "unknown")
            reasons[reason] = reasons.get(reason, 0) + 1
        gross_wins = sum(wins, ZERO)
        gross_losses = -sum(losses, ZERO)
        current_day = datetime.now(timezone.utc).date().isoformat()
        active_day = self.day == current_day
        used = self.day_losses if active_day else ZERO
        daily_limit = (self.day_start if active_day else self.balance) * DAILY_LIMIT
        remaining = max(ZERO, daily_limit - used)
        return {
            "sample_trades": len(pnls),
            "total_closed_trades": self.total_trades,
            "wins": len(wins), "losses": len(losses),
            "flat": len(pnls) - len(wins) - len(losses),
            "win_rate_pct": str(D(len(wins)) / len(pnls) * 100) if pnls else None,
            "average_net_pnl_eur": str(sum(pnls, ZERO) / len(pnls)) if pnls else None,
            "average_win_eur": str(gross_wins / len(wins)) if wins else None,
            "average_loss_eur": str(-gross_losses / len(losses)) if losses else None,
            "net_profit_factor": str(gross_wins / gross_losses) if gross_losses else None,
            "known_fees_eur": str(sum(known_fees, ZERO)),
            "fee_records": len(known_fees),
            "exit_reasons": reasons,
            "daily_risk": {
                "date_utc": current_day, "limit_eur": str(daily_limit),
                "used_eur": str(used), "remaining_eur": str(remaining),
                "entry_blocked": remaining <= ZERO,
            },
        }

    def snapshot(self, bid: D | None = None, ask: D | None = None, *, include_diagnostics: bool = True) -> dict:
        p = self.position
        mark = (bid if p and p.side == "long" else ask) if p else None
        pnl = self._pnl(mark) if mark is not None else None
        equity = self.balance + pnl if pnl is not None else self.balance if p is None else None
        return {
            "leverage": self.leverage, "balance_eur": str(self.balance),
            "equity_eur": str(self.balance + pnl) if pnl is not None else
                          (str(self.balance) if p is None else None),
            "realized_pnl_eur": str(self.balance - INITIAL),
            "net_pnl_eur": str(equity - INITIAL) if equity is not None else None,
            "return_pct": str((equity / INITIAL - 1) * 100) if equity is not None else None,
            "balance_history": [{"time": t["closed_at"], "balance_eur": t["balance_after_eur"]}
                                for t in self.trades if "balance_after_eur" in t],
            "day_realized_losses_eur": str(self.day_losses),
            "closed_trades": self.total_trades,
            "position": None if p is None else {
                "side": p.side, "entry": str(p.entry), "quantity": str(p.quantity),
                "margin_eur": str(p.margin), "stop": str(p.stop),
                "opened_at": p.opened_at,
                "notional_eur": str(p.entry * p.quantity),
                "margin_utilization_pct": str(p.margin / self.balance * 100) if self.balance > ZERO else None,
                "effective_account_leverage": str(p.entry * p.quantity / self.balance) if self.balance > ZERO else None,
                "planned_target_net_eur": str(p.planned_loss * 2),
                "target": str(p.target), "planned_loss_eur": str(p.planned_loss),
                "unrealized_net_pnl_eur": str(pnl) if pnl is not None else None,
            },
            "recent_trades": self.trades[-20:],
            **({"diagnostics": self.diagnostics()} if include_diagnostics else {}),
        }


class LeveragedPaperEngine:
    def __init__(self, store: PaperStateStore | None = None) -> None:
        self.store = store
        self.accounts = [Account(n) for n in (2, 3, 5)]
        if store is not None:
            checkpoint = store.load()
            if checkpoint is not None:
                self.accounts = self._restore(checkpoint)
        self.bid: D | None = None
        self.ask: D | None = None

    @staticmethod
    def _checkpoint(accounts: list[Account]) -> dict:
        records = []
        for account in accounts:
            record = asdict(account)
            for name in ("balance", "day_start", "day_losses"):
                record[name] = str(record[name])
            record["last_close"] = account.last_close.isoformat() if account.last_close else None
            if account.position is not None:
                record["position"] = {
                    key: str(value) if isinstance(value, D) else value for key, value in asdict(account.position).items()
                }
            records.append(record)
        return {"version": 1, "accounts": records}

    @staticmethod
    def _restore(checkpoint: dict, expected_leverages: tuple[int, ...] = (2, 3, 5)) -> list[Account]:
        records = checkpoint["accounts"]
        if tuple(r["leverage"] for r in records) != expected_leverages:
            raise ValueError("Invalid paper account set")
        accounts = []
        for raw in records:
            r = dict(raw)
            for name in ("balance", "day_start", "day_losses"):
                r[name] = D(r[name])
                if not r[name].is_finite() or r[name] < ZERO:
                    raise ValueError("Invalid paper balance")
            r["last_close"] = datetime.fromisoformat(r["last_close"]) if r["last_close"] else None
            if r["position"] is not None:
                p = dict(r["position"])
                if p["side"] not in {"long", "short"}:
                    raise ValueError("Invalid paper position side")
                for name in ("entry", "quantity", "margin", "stop", "target", "planned_loss"):
                    p[name] = D(p[name])
                    if not p[name].is_finite() or p[name] <= ZERO:
                        raise ValueError("Invalid paper position")
                r["position"] = Position(**p)
            accounts.append(Account(**r))
        return accounts

    def step(self, signal: str, bid: D, ask: D, now: datetime, stop_fraction: D = STOP, *, entry_allowed: bool = True) -> list[dict]:
        # Stage changes and publish them only after a successful durable commit.
        staged = deepcopy(self.accounts) if self.store is not None else self.accounts
        events = []
        for account in staged:
            event = account.step(signal, bid, ask, now, stop_fraction, entry_allowed=entry_allowed)
            if event:
                events.append({"leverage": account.leverage, "event": event})
        if self.store is not None:
            if events or any(a.day != b.day for a, b in zip(staged, self.accounts)):
                self.store.save(self._checkpoint(staged))
            self.accounts = staged
        self.bid, self.ask = bid, ask
        return events

    def snapshot(self) -> dict:
        return {
            "paper_only": True, "starting_capital_per_variant_eur": 100,
            "persistence": "sqlite_checkpoint" if self.store else "in_memory",
            "history_retention_per_variant": 100,
            "risk_per_trade_pct": 0.5, "max_planned_risk_eur": 0.5,
            "fee_per_side_pct_assumption": 0.26, "stop_distance_pct_range": [0.3, 2.0], "default_stop_distance_pct": 0.5,
            "daily_realized_loss_entry_limit_pct": 2, "cooldown_seconds": 60,
            "limitations": [
                "No funding charges yet; checkpoint retains the latest 100 closed trades per account.",
                "SQLite survives process restarts only if its filesystem is retained.",
                "Stops execute at observed bid/ask; gaps can exceed planned risk.",
                "Margin exhaustion is a simplified model, not exchange liquidation.",
                "Equal risk sizing can produce equal notional across leverages.",
                "Stopping the bot suspends quote processing and protective exits.",
            ],
            "variants": [a.snapshot(self.bid, self.ask) for a in self.accounts],
        }
