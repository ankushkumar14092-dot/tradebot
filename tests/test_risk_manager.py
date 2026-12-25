import math
from dataclasses import replace
from config import DEFAULT
from risk_manager import RiskManager, RateLimiter

R = lambda **k: RiskManager(replace(DEFAULT, **k))


def test_sizing_floor_and_cap():
    r = R()
    assert r.target_lots(0.9, 1736.0, 1e6) == 12                     # lot_cap binds
    assert r.target_lots(-0.9, 1736.0, 1e6) == -12
    assert R(lot_cap=20).target_lots(0.9, 1736.0, 1e6) == 20
    assert R(lot_cap=20).target_lots(1.0, 4000.0, 1e6) == 9          # 1e6/(25*4000*1.00025)=9.997 -> floor 9


def test_budget_floor_exact():
    n = R(lot_cap=20).target_lots(0.9, 4000.0, 1e6)
    assert n == math.floor(0.9 * 1e6 / (25 * 4000 * 1.00025))


def test_never_exceeds_exposure_or_limits():
    r = R(lot_cap=20)
    for px in (500, 1736, 3000, 9000):
        for eq in (2e5, 1e6, 5e6):
            n = abs(r.target_lots(1.0, px, eq))
            assert n <= 20 and n * 25 * px <= eq * 1.0 + 1e-6
    assert R(lot_cap=50).target_lots(1.0, 100.0, 1e9) == 20            # official +/-20 always wins
    assert R().target_lots(1.0, 1736.0, 1e6, account_limit=5) == 5


def test_invalid_inputs_flat():
    r = R()
    for mid, eq in ((0, 1e6), (-1, 1e6), (float("nan"), 1e6), (1736, 0), (1736, float("inf")), (None, 1e6), (True, 1e6)):
        assert r.target_lots(0.9, mid, eq) == 0
    assert r.target_lots(0.0, 1736, 1e6) == 0


def test_drawdown_halt_is_sticky():
    r = R(max_drawdown=0.25)
    assert not r.update_equity(1e6) and not r.update_equity(1.1e6)
    assert not r.update_equity(0.9e6)                                  # -18% from peak
    assert r.update_equity(0.8e6)                                      # -27%
    assert r.update_equity(1.5e6)                                      # sticky
    assert r.target_lots(0.9, 1736, 1e6) == 0


def test_bad_equity_does_not_change_state():
    r = R()
    r.update_equity(1e6)
    assert not r.update_equity(float("nan")) and r.peak == 1e6


def test_rate_limiter_window():
    rl = RateLimiter(4, 1.05)
    for i in range(4):
        assert rl.available(0.1 * i) > 0
        rl.record(0.1 * i)
    assert rl.available(0.5) == 0
    assert rl.available(1.06) == 1          # only the t=0.0 action has left the 1.05 s window
    assert rl.available(1.16) == 2 and rl.available(1.26) == 3 and rl.available(1.36) == 4
    rl.penalize(10.0, 1.0)
    assert rl.available(10.0) == 0 and rl.available(11.1) > 0
