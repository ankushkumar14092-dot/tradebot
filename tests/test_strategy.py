from dataclasses import replace
from datetime import date
from conftest import mk
from config import DEFAULT
from strategy import InventoriesFlip, bar_for_step

CFG = replace(DEFAULT, session_start_date="2026-12-16")   # Wednesday
NXT = "2026-12-17 08:00"                                    # Thursday


def clock(step):
    return {"bar": bar_for_step(date(2026, 12, 16), step), "next_bar": bar_for_step(date(2026, 12, 16), step + 1)}


def test_calendar_skips_weekends():
    s = date(2026, 12, 16)
    assert bar_for_step(s, 0) == "2026-12-16 08:00" and bar_for_step(s, 11) == "2026-12-16 19:00"
    assert bar_for_step(s, 12) == "2026-12-17 08:00"
    assert bar_for_step(s, 36) == "2026-12-21 08:00"       # Wed,Thu,Fri then Monday
    assert bar_for_step(date(2026, 12, 19), 0) == "2026-12-21 08:00"   # a Saturday start rolls to Monday


def test_decision_only_at_pre_open_tick_long_short():
    st = InventoriesFlip(CFG)
    assert st.on_tick(5, clock(5), [mk(bar=NXT)]) is None       # mid-day tick: nothing
    long = st.on_tick(11, clock(11), [mk(bar=NXT), mk("MACRO", "positive", bar=NXT)])
    assert long.target_fraction == CFG.target_fraction
    short = st.on_tick(11, clock(11), [mk("MACRO", "positive", bar=NXT)])
    assert short.target_fraction == -CFG.target_fraction


def test_missing_batch_keeps_position():
    st = InventoriesFlip(CFG)
    assert st.on_tick(11, clock(11), []) is None
    assert st.on_tick(11, clock(11), [mk(window="after_close", bar=NXT)]) is None


def test_clock_disagreement_never_trades():
    st = InventoriesFlip(CFG)
    c = {"bar": "2026-12-16 19:00", "next_bar": "2026-12-18 08:00"}
    assert st.on_tick(11, c, [mk(bar="2026-12-18 08:00")]) is None


def test_first_bar_uses_snapshot_news():
    st = InventoriesFlip(CFG)
    snap = [mk(bar="2026-12-16 08:00")]
    d = st.on_tick(0, clock(0), [], snapshot_news=snap)
    assert d.target_fraction > 0
    assert st.on_tick(0, clock(0), [], snapshot_news=[]) is None  # nothing known -> no trade


def test_flatten_once_before_end():
    st = InventoriesFlip(CFG)
    t = CFG.total_steps - CFG.flatten_bars_before_end
    assert st.on_tick(t - 1, clock(t - 1), []) is None
    d = st.on_tick(t, clock(t), [])
    assert d.target_fraction == 0.0 and "flatten" in d.reason
    assert st.on_tick(t + 1, clock(t + 1), []) is None


def test_deterministic():
    a = InventoriesFlip(CFG).on_tick(11, clock(11), [mk(bar=NXT)])
    b = InventoriesFlip(CFG).on_tick(11, clock(11), [mk(bar=NXT)])
    assert a == b


def test_late_batch_fallback_only_after_a_missed_open():
    st = InventoriesFlip(CFG)
    assert st.on_tick(11, clock(11), []) is None and st.missed == NXT
    d = st.on_tick(12, clock(12), [mk(bar=NXT)])                  # tick that closes the 08:00 bar delivers the batch
    assert d is not None and d.target_fraction > 0 and "LATE" in d.reason and st.missed is None
    st2 = InventoriesFlip(CFG)
    assert st2.on_tick(12, clock(12), [mk(bar=NXT)]) is None       # no missed open -> never trades on it
