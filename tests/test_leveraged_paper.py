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
