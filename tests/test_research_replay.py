from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from hencro.services.leveraged_paper import Account, FEE
from hencro.services.balanced_replay import replay_balanced
from hencro.services.research_replay import efficiency_ratio, research_replay, tighten_trailing_stop
from test_balanced_replay import make_candles


def test_research_replay_deterministic_and_matches_existing_baseline():
    candles = make_candles(90)
    result = research_replay(candles)
    assert result == research_replay(candles)
    assert result["paper_only"]
    baseline = replay_balanced(candles)
    for old, new in zip(baseline["scenarios"], result["scenarios"]):
        rows = {r["strategy"]: r for r in new["strategies"]}
        assert len(rows) == 6
        assert rows["cash"]["net_return_pct"] == 0
        assert rows["cash"]["closed_trades"] == 0
        assert rows["baseline"]["net_return_pct"] == old["variants"][0]["net_return_pct"]
        assert rows["baseline"]["closed_trades"] == old["variants"][0]["closed_trades"]
    assert research_replay(candles, fee_bps=10)["fee_bps_per_side"] == 10
    assert Account(2).fee_rate == FEE
    with pytest.raises(ValueError):
        research_replay(candles, fee_bps=1)
    with pytest.raises(ValueError):
        research_replay(candles[:20])


def test_regime_efficiency():
    assert efficiency_ratio([float(x) for x in range(21)]) == 1
    assert efficiency_ratio([float(x % 2) for x in range(21)]) == 0
    assert efficiency_ratio([100.] * 21) == 0


@pytest.mark.parametrize("signal, favorable, retreat", [
    ("buy", D("51000"), D("50950")),
    ("sell", D("49000"), D("49050")),
])
def test_trailing_stop_tightens_only_and_covers_modeled_fees(signal, favorable, retreat):
    account = Account(2)
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    assert account.step(signal, D("49999"), D("50001"), now) == "opened"
    p = account.position
    initial = p.stop
    distance = abs(p.entry - p.stop)
    assert not tighten_trailing_stop(account, D("49999"), D("50001"), distance)
    assert tighten_trailing_stop(account, favorable, favorable + 1, distance)
    stop = p.stop
    assert stop > initial if signal == "buy" else stop < initial
    assert account._pnl(stop) >= D("-0.000000000001")
    assert not tighten_trailing_stop(account, retreat, retreat + 1, distance)
    assert p.stop == stop


def test_fee_override_is_local_and_changes_net_pnl():
    a, b = Account(2), Account(2)
    b.fee_rate = D("0.001")
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    for account in (a, b):
        account.step("buy", D("49999"), D("50001"), now)
    assert a.fee_rate == FEE
    assert b.position.quantity > a.position.quantity
    assert a.position.planned_loss <= D("0.5000000000000000000000000001")
    assert b.position.planned_loss <= D("0.5000000000000000000000000001")
