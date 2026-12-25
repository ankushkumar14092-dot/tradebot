"""Unit tests for the research replay engine (research/engine.py): fills, fees, trade counting, no look-ahead."""
import numpy as np
from engine import simulate, metrics, lots_for, LOT, FEE


def run(E, px, fee=FEE, delay=0):
    return simulate(np.asarray(E, float), np.asarray(px, float), 0, len(E), fee=fee, delay=delay)


def test_lot_sizing_floors_and_caps():
    assert lots_for(0.9, 1e6, 1736.0) == 20          # capped at +/-20 (engine default cap)
    assert lots_for(-0.9, 1e6, 4000.0) == -9          # shorts size against the bid (mid*(1-fee))
    assert lots_for(0.0, 1e6, 100.0) == 0


def test_flat_price_long_costs_two_fees_and_is_one_trade():
    E = [0.5] + [np.nan] * 3 + [0.0] + [np.nan] * 2
    px = [1000.0] * 8
    r = run(E, px)
    n = lots_for(0.5, 1e6, 1000.0)
    assert len(r["trades"]) == 1
    assert abs(r["cost"] - 2 * n * LOT * 1000 * FEE) < 1e-6
    assert abs(r["equity"] - (1e6 - r["cost"])) < 1e-6


def test_clips_and_reductions_are_not_extra_trades():
    E = [0.9, np.nan, 0.45, np.nan, 0.0, np.nan]            # build 20 lots (4 clips), reduce to 10, then close
    r = run(E, [2000.0] * 7)
    assert len(r["trades"]) == 1 and r["clips"] >= 4


def test_reversal_closes_one_and_opens_next():
    E = [0.5, np.nan, -0.5, np.nan, 0.0, np.nan]
    r = run(E, [1000.0] * 7)
    assert len(r["trades"]) == 2 and [t[2] for t in r["trades"]] == [1, -1]


def test_pnl_sign_long_and_short_on_trend():
    up = np.linspace(1000, 1100, 11)
    assert run([1.0] + [np.nan] * 8 + [0.0], up)["equity"] > 1e6
    assert run([-1.0] + [np.nan] * 8 + [0.0], up)["equity"] < 1e6


def test_fill_uses_open_of_signal_bar_not_a_past_price():
    # signal for bar 1 at price 1000 then price doubles: fill must be at px[1], PnL measured from there
    E = [np.nan, 1.0, 0.0, np.nan]
    r = run(E, [900.0, 1000.0, 1100.0, 1100.0, 1100.0])
    n = lots_for(1.0, 1e6, 1000.0)
    expect = n * LOT * 100 - n * LOT * 1000 * FEE - n * LOT * 1100 * FEE
    assert abs(r["equity"] - 1e6 - expect) < 1e-3


def test_one_bar_delay_moves_fill_later():
    px = [1000, 1100, 1100, 1100, 1100, 1100, 1100]
    now, late = run([1.0, np.nan, np.nan, np.nan, 0.0, np.nan], px), run([1.0, np.nan, np.nan, np.nan, 0.0, np.nan], px, delay=1)
    assert now["equity"] > late["equity"]


def test_forced_liquidation_at_end():
    r = run([1.0, np.nan, np.nan], [1000.0] * 4)
    assert r["pos"][-1] != 0 and len(r["trades"]) == 1       # position still on during the last bar, closed at the end


def test_metrics_sanity():
    px = 1000 * np.cumprod(1 + np.r_[0, np.random.default_rng(1).normal(0, .002, 400)])
    E = np.full(400, np.nan); E[0] = 1.0
    m = metrics(run(E, px))
    assert m["maxdd"] >= 0 and m["trades"] == 1 and abs(m["gross"] - m["net"] - m["cost"]) < 1e-9
