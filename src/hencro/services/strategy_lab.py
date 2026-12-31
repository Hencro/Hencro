"""Parallel experimental paper strategies; independent of the existing leverage accounts."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal as D

from hencro.services.kraken_stream import BalancedTickStrategy, _ema
from hencro.services.leveraged_paper import Account, FEE, LeveragedPaperEngine
from hencro.services.paper_state_store import PaperStateStore

PROFILES = {
    "conservative": {"label": "Konservativ", "cooldown": 300, "atr_units": 4, "cost_multiple": "2", "confirm_entry": 2, "confirm_exit": 2},
    "balanced": {"label": "Ausgewogen", "cooldown": 180, "atr_units": 6, "cost_multiple": "1.5", "confirm_entry": 1, "confirm_exit": 2},
    "dynamic": {"label": "Dynamisch", "cooldown": 60, "atr_units": 8, "cost_multiple": "1.25", "confirm_entry": 1, "confirm_exit": 1},
}


def cost_allowed(profile: dict, atr_fraction: float, bid: D, ask: D) -> bool:
    if not (0 < bid <= ask) or not 0.0001 <= atr_fraction <= 0.01:
        return False
    spread = (ask - bid) / ((ask + bid) / 2)
    if spread > D("0.0025"):
        return False
    return D(profile["atr_units"]) * D(str(atr_fraction)) >= D(profile["cost_multiple"]) * (2 * FEE + spread)


class StrategyLab:
    def __init__(self, store: PaperStateStore | None = None):
        self.store = store
        self.accounts = [Account(2) for _ in PROFILES]
        self.started_at = None
        if store is not None:
            saved = store.load()
            if saved is not None:
                if saved.get("strategy_ids") != list(PROFILES):
                    raise ValueError("Invalid strategy lab checkpoint")
                self.accounts = LeveragedPaperEngine._restore(saved, (2, 2, 2))
                self.started_at = saved.get("started_at")
        self.bid = self.ask = None
        self.reset_signals()

    def reset_signals(self):
        # Warmup and confirmations reset on restart; balances and positions do not.
        self.last_observed = None
        self.last_bucket = None
        self.confirmed = {name: ("hold", 0) for name in PROFILES}
        self.decisions = {name: {"signal": "hold", "reason": "Warte auf Kursdaten"} for name in PROFILES}
        self.bid = self.ask = None

    @staticmethod
    def _direction(closes: list[float], price: float, rsi: float, atr: float, dynamic: bool) -> str:
        fast, slow = (5, 13) if dynamic else (9, 21)
        short, long = _ema(closes, fast), _ema(closes, slow)
        momentum = price / closes[-(3 if dynamic else 5)] - 1
        threshold = 0.00035 if dynamic else 0.0005
        if dynamic and abs(short - long) < 0.25 * atr:
            return "hold"
        if short > long and momentum > threshold and (45 if dynamic else 50) < rsi < (75 if dynamic else 70):
            return "buy"
        if short < long and momentum < -threshold and (25 if dynamic else 30) < rsi < (55 if dynamic else 50):
            return "sell"
        return "hold"

    def step(self, strategy: BalancedTickStrategy, baseline_signal: str, quote, now: datetime) -> list[dict]:
        bid, ask = quote.bid, quote.ask
        if bid is None or ask is None or not (0 < bid <= ask):
            return []
        if self.last_observed is not None and quote.observed_at < self.last_observed:
            return []
        self.last_observed = quote.observed_at
        staged = deepcopy(self.accounts) if self.store is not None else self.accounts
        events = []
        ind = strategy.indicators
        ready = len(strategy.bars) >= 30 and bool(ind) and quote.last is not None
        spread_ok = (ask - bid) / ((ask + bid) / 2) <= D("0.0025")
        if not ready:
            self.confirmed = {name: ("hold", 0) for name in PROFILES}
            self.last_bucket = None
        elif spread_ok:
            closes = [bar[3] for bar in strategy.bars]
            rsi, atr = ind["rsi14"], ind["atr14_eur"]
            if strategy.bucket != self.last_bucket:
                # A gap may have skipped a confirmation; never count repeated ticks.
                consecutive = self.last_bucket is not None and strategy.bucket == self.last_bucket + 1
                for name in PROFILES:
                    closed_direction = self._direction(closes, closes[-1], rsi, atr, name == "dynamic")
                    old, count = self.confirmed[name]
                    self.confirmed[name] = (closed_direction,
                        count + 1 if consecutive and old == closed_direction and closed_direction != "hold"
                        else int(closed_direction != "hold"))
                self.last_bucket = strategy.bucket
        for account, name in zip(staged, PROFILES):
            profile = PROFILES[name]
            signal = "hold"
            allowed = False
            reason = "Aufwärmphase"
            if ready and spread_ok:
                signal = (self._direction(closes, float(quote.last), rsi, atr, True)
                          if name == "dynamic" else baseline_signal)
                direction, count = self.confirmed[name]
                confirmation = direction == signal and count >= profile["confirm_entry"]
                costs = cost_allowed(profile, ind["atr_fraction"], bid, ask)
                allowed = costs and confirmation
                reason = ("Kein bestätigtes Signal" if signal == "hold" or not confirmation
                          else "Kostenfilter blockiert Einstieg" if not costs
                          else "Einstiegssignal bestätigt")
                # Only reverse-signal exits wait for confirmation. Stops and targets
                # always use fresh bid/ask even in warmup or with an entry gate.
                if account.position and (direction != signal or count < profile["confirm_exit"]):
                    signal = "hold"
            elif ready:
                reason = "Spread zu groß"
            event = account.step(signal, bid, ask, now, strategy.stop_fraction,
                                 entry_allowed=allowed, cooldown_seconds=profile["cooldown"])
            self.decisions[name] = {"signal": signal, "reason": reason}
            if event:
                events.append({"strategy": name, "event": event})
        started_at = self.started_at or now.isoformat()
        if self.store is not None:
            if self.started_at is None or events or any(a.day != b.day for a, b in zip(staged, self.accounts)):
                checkpoint = LeveragedPaperEngine._checkpoint(staged)
                checkpoint.update(strategy_ids=list(PROFILES), started_at=started_at)
                self.store.save(checkpoint)
            self.accounts = staged
        self.started_at = started_at
        self.bid, self.ask = bid, ask
        return events

    def snapshot(self) -> dict:
        return {
            "paper_only": True, "started_at": self.started_at,
            "accounts": [
                {**account.snapshot(self.bid, self.ask), "strategy_id": name,
                 "strategy_label": profile["label"], "profile": profile,
                 "decision": self.decisions[name]}
                for account, (name, profile) in zip(self.accounts, PROFILES.items())
            ],
        }
