from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

from hencro.domain.market_data import Quote
from hencro.services.kraken_stream import BalancedTickStrategy
from hencro.services.leveraged_paper import Account, LeveragedPaperEngine
from hencro.services.paper_state_store import PaperStateStore
from hencro.services.strategy_lab import PROFILES, StrategyLab, cost_allowed


NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


def quote(now=NOW, bid=D("49999"), ask=D("50001")):
    return Quote(instrument_id="crypto:btc-eur", symbol="BTC/EUR",
                 bid=bid, ask=ask, last=(bid + ask) / 2, currency="EUR",
                 provider="test", observed_at=now, received_at=now)


def ready_strategy(now=NOW):
    s = BalancedTickStrategy()
    s.bars.extend([(50000., 50200., 49800., 50000.)] * 30)
    s.bucket = int(now.timestamp()) // 60
    s.indicators = {"rsi14": 60., "atr14_eur": 200., "atr_fraction": 0.004}
    return s


def test_cost_filters_distinct_and_spread_protection():
    bid, ask = D("49999"), D("50001")
    assert not cost_allowed(PROFILES["conservative"], .0015, bid, ask)
    assert cost_allowed(PROFILES["balanced"], .0015, bid, ask)
    assert cost_allowed(PROFILES["dynamic"], .001, bid, ask)
    assert not cost_allowed(PROFILES["dynamic"], .004, D("49000"), D("51000"))


def test_lab_independent_persistent_and_confirmations_count_minutes(tmp_path, monkeypatch):
    main_store = PaperStateStore(tmp_path / "paper.sqlite3")
    original = LeveragedPaperEngine(main_store)
    original.step("buy", D("49999"), D("50001"), NOW)
    original_state = main_store.load()
    store = PaperStateStore(tmp_path / "paper.sqlite3.strategies")
    lab = StrategyLab(store)
    assert [a.balance for a in lab.accounts] == [D(100)] * 3
    assert len({id(a) for a in lab.accounts}) == 3
    s = ready_strategy()
    monkeypatch.setattr(StrategyLab, "_direction", staticmethod(lambda *args: "buy"))
    events = lab.step(s, "buy", quote(), NOW)
    assert [e["strategy"] for e in events] == ["balanced", "dynamic"]
    assert lab.accounts[0].position is None
    t = NOW + timedelta(seconds=20)
    assert not lab.step(s, "buy", quote(t), t)
    assert lab.accounts[0].position is None
    t = NOW + timedelta(minutes=1)
    s.bucket += 1
    assert lab.step(s, "buy", quote(t), t) == [{"strategy": "conservative", "event": "opened"}]
    assert all(a.position.planned_loss <= D("0.5000000000000000000000000001") for a in lab.accounts)
    restored = StrategyLab(store)
    assert [a.position for a in restored.accounts] == [a.position for a in lab.accounts]
    assert restored.started_at == NOW.isoformat()
    assert main_store.load() == original_state
    # Protective stop-loss exits remain active before signals finish warming up.
    t += timedelta(minutes=1)
    events = restored.step(BalancedTickStrategy(), "hold", quote(t, D("49000"), D("49001")), t)
    assert len(events) == 3
    assert all(e["event"] == "stop_loss" for e in events)
    assert all(a.position is None for a in restored.accounts)
    assert all(a.total_trades == 1 for a in StrategyLab(store).accounts)
    assert main_store.load() == original_state


def test_reverse_waits_for_two_distinct_closed_bars(monkeypatch):
    lab = StrategyLab()
    s = ready_strategy()
    monkeypatch.setattr(StrategyLab, "_direction", staticmethod(lambda *args: "buy"))
    lab.step(s, "buy", quote(), NOW)
    assert lab.accounts[1].position is not None
    monkeypatch.setattr(StrategyLab, "_direction", staticmethod(lambda *args: "sell"))
    t = NOW + timedelta(minutes=1)
    s.bucket += 1
    lab.step(s, "sell", quote(t), t)
    assert lab.accounts[1].position is not None
    t += timedelta(seconds=10)
    lab.step(s, "sell", quote(t), t)
    assert lab.accounts[1].position is not None
    t = NOW + timedelta(minutes=2)
    s.bucket += 1
    events = lab.step(s, "sell", quote(t), t)
    assert {"strategy": "balanced", "event": "reverse_signal"} in events


def test_custom_cooldown_does_not_change_default_and_loss_limit():
    a = Account(2)
    a.step("buy", D("49999"), D("50001"), NOW)
    a.step("sell", D("49999"), D("50001"), NOW + timedelta(seconds=1))
    t = NOW + timedelta(seconds=62)
    assert a.step("buy", D("49999"), D("50001"), t, cooldown_seconds=300) is None
    assert a.step("buy", D("49999"), D("50001"), t) == "opened"
    a.position = None
    a.last_close = None
    a.day_losses = D("2")
    assert a.step("buy", D("49999"), D("50001"), t, cooldown_seconds=60) is None
