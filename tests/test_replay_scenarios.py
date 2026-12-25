"""End-to-end: the real Bot.handle path on historical replay, with fault injection."""
import json
import numpy as np
import pytest
from dataclasses import replace
from conftest import mk
from config import DEFAULT
from main import Bot, ClockMismatch, StateStore
from replay import FakeExchange, load_history, run_replay, tick_stream
from strategy import bar_for_step

START = 1396
DAYS = 170


def cfg_for(prices, start=START, days=DAYS, **kw):
    return replace(DEFAULT, session_start_date=prices[start * 12]["timestamp"][:10], session_days=days, **kw)


@pytest.fixture(scope="module")
def base(hist):
    p, n = hist
    return run_replay(p, n, START, DAYS)


def test_runs_flat_at_end_and_counts(base):
    assert base["final_pos"] == 0 and base["fx"].rate_hits == 0
    assert base["completed_trades"] >= 8 and base["decisions"] == DAYS + 1       # 170 daily decisions + final flatten


def test_decisions_match_research_signal(hist, base):
    """The live strategy must give the same long/short sign as the research backtest signal on every day."""
    import strategies as S
    p, n = hist
    cfg = cfg_for(p)
    fx = FakeExchange(cfg); bot = Bot(fx, cfg, now=fx.now); bot.start()
    signs = []
    orig = bot.strategy.on_tick

    def spy(step, clock, news, snapshot_news=None):
        d = orig(step, clock, news, snapshot_news)
        if d is not None and d.reason != "end-of-session flatten":
            signs.append(np.sign(d.target_fraction))
        return d
    bot.strategy.on_tick = spy
    for m in tick_stream(p, n, START, DAYS):
        if m["type"] == "tick":
            fx.mid = m["mid"]; fx.t += .5
        bot.handle(m)
    research = np.sign(S.INV[START:START + DAYS])
    assert len(signs) == DAYS and np.array_equal(np.array(signs), research)


def test_close_to_research_backtest(hist, base):
    """Same rules, order-level fills: net return within a few points of the research engine."""
    from robust import sim_rate
    import strategies as S
    ref = sim_rate(S.day(S.INV), S.PX, START * 12, (START + DAYS) * 12, size=.9, cap=12, per_bar=2, per_window=4, window=2)
    net_ref = 100 * (ref["equity"] / 1e6 - 1)
    assert abs(base["net_pct"] - net_ref) < 4.0, (base["net_pct"], net_ref)


def test_deterministic(hist, base):
    p, n = hist
    again = run_replay(p, n, START, DAYS)
    assert again["net_pct"] == base["net_pct"] and again["orders"] == base["orders"]


def test_duplicate_callbacks_are_noops(hist, base):
    p, n = hist
    msgs = []
    for m in tick_stream(p, n, START, DAYS):
        msgs.append(m)
        if m["type"] == "tick":
            msgs.append(dict(m))                      # every tick delivered twice
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["orders"] == base["orders"] and abs(r["net_pct"] - base["net_pct"]) < 1e-9 and r["bot"].stats["duplicates"] == DAYS * 12


def test_missing_news_holds_position(hist):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    day = 40
    t = [m for m in msgs if m.get("type") == "tick" and m["step"] == day * 12 - 1][0]
    t["news"] = []                                    # the 19:00 tick delivered no headlines
    r = run_replay(p, n, START, DAYS, messages=msgs)
    pos = r["pos"]
    assert pos[day * 12] == pos[day * 12 - 1] and pos[day * 12 + 5] == pos[day * 12 - 1] and r["final_pos"] == 0


def test_late_batch_is_traded_one_bar_late_not_earlier(hist, base):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    d = 50
    a = [m for m in msgs if m.get("type") == "tick" and m["step"] == d * 12 - 1][0]
    b = [m for m in msgs if m.get("type") == "tick" and m["step"] == d * 12][0]
    late = a["news"]
    b["news"], a["news"] = late, []                   # the open batch arrives one tick late (clock.bar = the 08:00 bar)
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["pos"][d * 12 - 1] == base["pos"][d * 12 - 1]
    assert r["pos"][d * 12 + 3] == base["pos"][d * 12 + 3]               # caught up after the late trade
    assert r["bot"].stats["decisions"] == DAYS + 1 and abs(r["net_pct"] - base["net_pct"]) < 1.0


def test_batch_never_arrives_holds(hist):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    d = 50
    for m in msgs:
        if m.get("type") == "tick" and m["step"] in (d * 12 - 1, d * 12):
            m["news"] = []
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["pos"][d * 12 + 5] == r["pos"][d * 12 - 1] and r["bot"].stats["decisions"] == DAYS


def test_conflicting_headlines_resolved_by_presence(hist):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    t = [m for m in msgs if m.get("type") == "tick" and m["step"] == 60 * 12 - 1][0]
    bar = t["qualifier"]["next_bar"]
    t["news"] = [mk(bar=bar, sent="positive"), mk(bar=bar, sent="negative", ts="x")]
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["pos"][60 * 12 + 4] > 0 and r["final_pos"] == 0


def test_order_rejections_recover(hist, base):
    p, n = hist

    def hook(step, fx, msg):
        if step in (11, 12 * 30 - 1, 12 * 90 - 1):
            fx.reject_next = 2
    r = run_replay(p, n, START, DAYS, hook=hook)
    assert r["final_pos"] == 0 and r["bot"].exec.refusals >= 3 and abs(r["net_pct"] - base["net_pct"]) < 3


def test_unknown_outcome_never_double_trades(hist):
    p, n = hist

    def hook(step, fx, msg):
        if step % 12 == 11 and step < 600:
            fx.timeout_after_fill = 1
    r = run_replay(p, n, START, DAYS, hook=hook)
    assert max(abs(x) for x in r["pos"]) <= 12 and r["final_pos"] == 0


def test_position_mismatch_is_reconciled_at_next_decision(hist):
    p, n = hist

    def hook(step, fx, msg):
        if step == 12 * 20 + 3:
            fx.pos += 3                               # someone traded this bot's lots by hand
    r = run_replay(p, n, START, DAYS, hook=hook)
    assert abs(r["pos"][12 * 21 + 3]) == 12 and r["final_pos"] == 0


def test_shared_account_blocks_trading(hist):
    p, n = hist
    fx = FakeExchange(cfg_for(p)); fx.team_extra = 3
    r = run_replay(p, n, START, DAYS, fx=fx)
    assert r["orders"] == 0 and r["final_pos"] == 0


def test_action_rate_limit_respected_even_with_server_429(hist):
    p, n = hist
    r = run_replay(p, n, START, DAYS, hook=lambda s, fx, m: setattr(fx, "rate_limit_next", 2) if s % 12 == 11 else None)
    assert r["final_pos"] == 0 and r["fx"].rate_hits > 0
    ts = [t for t, _, _ in r["fx"].orders]
    for i, t0 in enumerate(ts):
        assert sum(1 for t in ts[i:] if t - t0 < 1.0) <= 5


def test_forced_exit_before_end(base):
    assert base["pos"][-1] == 0 and base["pos"][-3] == 0 and base["final_pos"] == 0


def test_restart_recovery_matches_uninterrupted(hist, base, tmp_path):
    p, n = hist
    cfg = cfg_for(p)
    fx = FakeExchange(cfg); store = StateStore(tmp_path / "s.json")
    msgs = list(tick_stream(p, n, START, DAYS))
    bot = Bot(fx, cfg, store=store, now=fx.now); bot.start()
    cut = 12 * 70 + 7                                 # crash mid-day
    for m in msgs[: cut + 1]:
        if m["type"] == "tick":
            fx.mid = m["mid"]; fx.t += .5
        bot.handle(m)
    pos_before = fx.pos
    bot2 = Bot(fx, cfg, store=store, now=fx.now); bot2.start()   # fresh process, same account + state file
    assert fx.pos == pos_before
    for m in msgs[cut + 1:]:
        if m["type"] == "tick":
            fx.mid = m["mid"]; fx.t += .5
        bot2.handle(m)
    assert fx.pos == 0 and abs(100 * (fx.equity() / 1e6 - 1) - base["net_pct"]) < 1e-6


def test_restart_misses_ticks_recovered_ticks_do_not_trade(hist):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    for m in msgs:
        if m["type"] == "tick" and 12 * 30 <= m["step"] < 12 * 31:
            m["recovered"] = True                     # a whole day delivered as recovered (reconnect) ticks
            m.pop("qualifier", None)
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["bot"].stats["recovered"] == 12 and r["final_pos"] == 0


def test_wrong_challenge_clock_stops_and_flattens(hist):
    p, n = hist
    cfg = replace(cfg_for(p), session_start_date="2026-12-23")
    fx = FakeExchange(cfg); bot = Bot(fx, cfg, now=fx.now); bot.start()
    fx.pos = 4
    with pytest.raises(ClockMismatch):
        for m in tick_stream(p, n, START, DAYS):
            if m["type"] == "tick":
                fx.mid = m["mid"]; fx.t += .5
            bot.handle(m)
    assert fx.pos == 0 and bot.risk.halted


def test_drawdown_halt_flattens_and_stays_flat(hist):
    p, n = hist
    r = run_replay(p, n, START, DAYS, cfg=cfg_for(p, max_drawdown=0.002))
    assert r["bot"].risk.halted and r["final_pos"] == 0 and r["orders"] < 60


def test_bad_ticks_are_skipped(hist):
    p, n = hist
    msgs = list(tick_stream(p, n, START, DAYS))
    for m in msgs:
        if m.get("type") == "tick" and m["step"] in (100, 101, 102):
            m["mid"] = [None, float("nan"), -5.0][m["step"] - 100]
    r = run_replay(p, n, START, DAYS, messages=msgs)
    assert r["bot"].stats["skipped"] == 3 and r["final_pos"] == 0


def test_state_file_roundtrip(tmp_path):
    s = StateStore(tmp_path / "x.json"); s.save({"session_start_date": "a", "peak_equity": 5.0})
    assert s.load("a")["peak_equity"] == 5.0 and s.load("b") == {}
    (tmp_path / "x.json").write_text("{bad")
    assert s.load("a") == {}
