from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

from hencro.services.leveraged_paper import Account, LeveragedPaperEngine

NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


def test_independent_accounts_respect_planned_risk_and_margin():
    engine = LeveragedPaperEngine()
    events = engine.step("buy", D("49999"), D("50001"), NOW)
    assert [event["leverage"] for event in events] == [2, 3, 5]
    for account in engine.accounts:
        p = account.position
        assert p is not None
        assert p.planned_loss <= D("0.5000000000000000000000000001")
        assert p.margin <= account.balance
        assert account.balance == D("100")
    assert len({id(account.position) for account in engine.accounts}) == 3


def test_stop_executes_on_hold_and_includes_fees():
    a = Account(2)
    assert a.step("buy", D("49999"), D("50001"), NOW) == "opened"
    stop = a.position.stop
    assert a.step("hold", stop, stop + D("1"), NOW + timedelta(seconds=1)) == "stop_loss"
    assert abs(a.balance - D("99.5")) < D("0.000001")
    assert a.position is None
    assert a.step("buy", D("49999"), D("50001"), NOW + timedelta(seconds=20)) is None
    assert a.step("buy", D("49999"), D("50001"), NOW + timedelta(seconds=61)) == "opened"


def test_short_target_produces_net_reward():
    a = Account(5)
    assert a.step("sell", D("49999"), D("50001"), NOW) == "opened"
    target = a.position.target
    assert a.step("hold", target - D("1"), target, NOW + timedelta(seconds=1)) == "take_profit"
    assert abs(a.balance - D("101")) < D("0.000001")


def test_spread_blocks_entry_but_not_protection():
    a = Account(3)
    assert a.step("buy", D("49000"), D("51000"), NOW) is None
    assert a.step("buy", D("49999"), D("50001"), NOW) == "opened"
    assert a.step("hold", D("49000"), D("51000"), NOW + timedelta(seconds=1)) == "stop_loss"
    assert a.balance < D("99.5")  # Gap risk is not a guaranteed loss cap.


def test_daily_loss_limit_blocks_entries():
    a = Account(2)
    a.day = NOW.date().isoformat()
    a.day_losses = D("2")
    assert a.step("buy", D("49999"), D("50001"), NOW) is None
    assert a.step("buy", D("49999"), D("50001"), NOW + timedelta(days=1)) == "opened"


def test_reverse_signal_closes_without_immediate_reentry():
    a = Account(5)
    a.step("buy", D("49999"), D("50001"), NOW)
    assert a.step("sell", D("49999"), D("50001"), NOW + timedelta(seconds=1)) == "reverse_signal"
    assert a.position is None


def test_checkpoint_restores_open_positions_and_closed_trades(tmp_path):
    from hencro.services.paper_state_store import PaperStateStore

    store = PaperStateStore(tmp_path / "paper.sqlite3")
    first = LeveragedPaperEngine(store)
    first.step("buy", D("49999"), D("50001"), NOW)
    restored = LeveragedPaperEngine(store)
    assert restored.accounts[0].position == first.accounts[0].position
    assert restored.accounts[0].balance == D("100")
    stop = restored.accounts[0].position.stop
    restored.step("hold", stop, stop + D("1"), NOW + timedelta(seconds=1))
    again = LeveragedPaperEngine(store)
    assert again.accounts[0].position is None
    assert abs(again.accounts[0].balance - D("99.5")) < D("0.000001")
    assert again.accounts[0].total_trades == 1
    assert len(again.accounts[0].trades) == 1


def test_checkpoint_failure_never_publishes_uncommitted_trade(tmp_path, monkeypatch):
    import pytest
    from hencro.services.paper_state_store import PaperStateStore

    store = PaperStateStore(tmp_path / "paper.sqlite3")
    engine = LeveragedPaperEngine(store)

    def fail(_):
        raise OSError("disk unavailable")

    monkeypatch.setattr(store, "save", fail)
    with pytest.raises(OSError):
        engine.step("buy", D("49999"), D("50001"), NOW)
    assert all(a.position is None and a.balance == D("100") for a in engine.accounts)


def test_restart_intent_is_disabled_by_default_and_persists(tmp_path):
    from hencro.services.paper_state_store import PaperStateStore
    db = tmp_path / "paper.sqlite3"
    store = PaperStateStore(db)
    assert store.should_resume() is False
    store.set_run_intent(True)
    assert PaperStateStore(db).should_resume() is True
    store.set_run_intent(False)
    assert PaperStateStore(db).should_resume() is False


def test_dashboard_metrics_and_history_survive_restart(tmp_path):
    from hencro.services.paper_state_store import PaperStateStore
    store = PaperStateStore(tmp_path / "dashboard.sqlite3")
    engine = LeveragedPaperEngine(store)
    engine.step("buy", D("49999"), D("50001"), NOW)
    snapshot = engine.snapshot()["variants"][0]
    p = snapshot["position"]
    assert D(p["notional_eur"]) == D(p["margin_eur"]) * 2
    assert D(p["effective_account_leverage"]) < D("2")
    assert p["opened_at"] == NOW.isoformat()
    stop = D(p["stop"])
    engine.step("hold", stop, stop + D("1"), NOW + timedelta(seconds=1))
    restored = LeveragedPaperEngine(store).snapshot()["variants"][0]
    trade = restored["recent_trades"][-1]
    assert D(trade["fees_eur"]) > 0
    assert trade["opened_at"] == NOW.isoformat()
    assert restored["balance_history"][-1]["balance_eur"] == restored["balance_eur"]
    assert abs(D(restored["net_pnl_eur"]) + D("0.5")) < D("0.000001")


def test_entry_filter_does_not_disable_protective_exits():
    a = Account(2)
    assert a.step("buy", D("49999"), D("50001"), NOW, entry_allowed=False) is None
    assert a.position is None
    assert a.step("buy", D("49999"), D("50001"), NOW) == "opened"
    stop = a.position.stop
    assert a.step("hold", stop, stop + D("1"), NOW + timedelta(seconds=1), entry_allowed=False) == "stop_loss"


def test_diagnostics_report_actual_fees_and_losses():
    now = datetime.now(timezone.utc)
    a = Account(3)
    a.step("buy", D("49999"), D("50001"), now)
    stop = a.position.stop
    a.step("hold", stop, stop + D("1"), now + timedelta(seconds=1))
    stats = a.diagnostics()
    assert stats["sample_trades"] == 1
    assert stats["losses"] == 1
    assert stats["wins"] == 0
    assert stats["exit_reasons"] == {"stop_loss": 1}
    assert D(stats["known_fees_eur"]) > 0
    assert abs(D(stats["daily_risk"]["remaining_eur"]) - D("1.5")) < D("0.000001")
    assert not stats["daily_risk"]["entry_blocked"]
    a.day_losses = D("2")
    assert a.diagnostics()["daily_risk"]["entry_blocked"]
