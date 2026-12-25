import pytest
from dataclasses import replace
from config import DEFAULT
from execution import Executor, bot_positions, PositionError
from replay import FakeExchange, FakeAPIError

CFG = DEFAULT


def mkx(**kw):
    fx = FakeExchange(CFG); fx.mid = 1736.0
    for k, v in kw.items():
        setattr(fx, k, v)
    return fx, Executor(fx, CFG, now=fx.now)


def drain(ex, fx, goal, ticks=6):
    r = None
    for s in range(ticks):
        fx.t += 0.5
        r = ex.sync(goal, s, 99)
        if r.done:
            break
    return r


def test_clips_never_exceed_five_and_reach_goal():
    fx, ex = mkx()
    assert drain(ex, fx, 12).done and fx.pos == 12 and max(q for _, _, q in fx.orders) <= 5


def test_reversal_closes_old_side_first():
    fx, ex = mkx(); fx.pos = 12
    drain(ex, fx, -12)
    assert fx.pos == -12 and len(fx.closed) == 1
    sides = [(s, q) for _, s, q in fx.orders]
    assert sides[0][0] == "sell" and sum(q for s, q in sides if s == "sell") == 24


def test_rate_budget_defers_instead_of_sleeping():
    fx, ex = mkx(); fx.pos = 12
    r = ex.sync(-12, 0, 99)                                   # needs 5 clips, budget is 4 per window
    assert not r.done and r.note == "rate_budget" and fx.rate_hits == 0
    assert drain(ex, fx, -12).done and fx.rate_hits == 0


def test_server_429_is_handled():
    fx, ex = mkx(rate_limit_next=2)
    r = ex.sync(5, 0, 99)
    assert not r.done and r.note == "429"
    assert drain(ex, fx, 5, ticks=12).done and fx.pos == 5


def test_refusal_shrinks_then_succeeds():
    fx, ex = mkx(reject_next=1)
    r = ex.sync(12, 0, 99)
    assert not r.done and ex.clip_limit == 2
    assert drain(ex, fx, 12, ticks=20).done and fx.pos == 12


def test_persistent_refusal_is_bounded():
    fx, ex = mkx(reject_next=10 ** 6)
    for s in range(30):
        fx.t += 0.5; ex.sync(12, s, 99)
    assert fx.pos == 0 and ex.orders_sent < 40


def test_timeout_after_fill_does_not_double_send():
    fx, ex = mkx(timeout_after_fill=1)
    r = ex.sync(5, 0, 99)
    assert fx.pos == 5 and r.done and r.note == "reconciled_after_error" and len(fx.orders) == 1


def test_timeout_before_fill_retries_once_confirmed():
    fx, ex = mkx(timeout_before_fill=1)
    r = ex.sync(5, 0, 99)
    assert fx.pos == 0 and not r.done
    assert drain(ex, fx, 5).done and fx.pos == 5


def test_partial_fill_continues():
    fx, ex = mkx(partial_next=1)
    assert drain(ex, fx, 7).done and fx.pos == 7


def test_shared_account_refused_and_missing_bot_block_fails_closed():
    fx, ex = mkx(team_extra=2)
    r = ex.sync(5, 0, 99)
    assert r.done and fx.pos == 0 and "shared" in r.note
    fx2, ex2 = mkx(no_bot_block=True)
    r = ex2.sync(5, 0, 99)
    assert fx2.pos == 0 and not r.done
    with pytest.raises(PositionError):
        bot_positions(fx2.account())


def test_entry_not_chased_after_deadline():
    fx, ex = mkx()
    r = ex.sync(12, 10, 5)                                    # decision for step 2, now step 10, window ended
    assert fx.pos == 0 and r.done


def test_stale_reduction_still_allowed():
    fx, ex = mkx(); fx.pos = 10
    drain(ex, fx, 0)
    assert fx.pos == 0


def test_account_read_failure_does_nothing():
    fx, ex = mkx(account_fails=1)
    r = ex.sync(5, 0, 99)
    assert fx.pos == 0 and not r.done and r.note == "read_error"


def test_position_limit_never_violated():
    fx, ex = mkx(); fx.pos = 20
    r = ex.sync(25, 0, 99)                                     # impossible goal
    assert fx.pos == 20 and r.done
