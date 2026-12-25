"""Module 3 - strategy (pure, deterministic; no I/O, no clock, no randomness).

INVENTORIES-FLIP: at each trading day's 08:00 open hold LONG when a NEGATIVE-sentiment INVENTORIES headline was published
in that day's pre-open window, otherwise SHORT. Hold until the next daily decision (open-to-open). Flat before the end.
Research: research/FINAL_RECOMMENDATION.md."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from config import Config
from news_processor import Digest, digest, norm_bar


@dataclass(frozen=True)
class Decision:
    step: int
    target_fraction: float      # signed fraction of equity (+ long / - short / 0 flat)
    confidence: float           # 1.0 = rule fired on a complete batch (the research signal is binary)
    reason: str


def bar_for_step(start: date, step: int, bars_per_day: int = 12) -> str:
    """Clock of bar `step` (08:00 is the first bar of the session, Mon-Fri only)."""
    d, k = divmod(step, bars_per_day)
    cur = start
    while cur.weekday() >= 5:
        cur += timedelta(days=1)
    n = 0
    while n < d:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            n += 1
    return f"{cur.isoformat()} {8 + k:02d}:00"


class InventoriesFlip:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.start = date.fromisoformat(cfg.session_start_date)
        self.flat_sent = False
        self.missed: str | None = None          # open bar whose batch had not arrived at the 19:00 tick (late-batch fallback)

    def expected_bar(self, step: int) -> str:
        return bar_for_step(self.start, step, self.cfg.bars_per_day)

    def signal(self, news, bar: str) -> tuple[float | None, Digest]:
        d = digest(news, bar, self.cfg.signal_window, self.cfg.signal_category, self.cfg.signal_sentiment)
        if not d.complete:
            return None, d                      # unknown -> keep the current position, never guess
        return (1.0 if d.hit else -1.0), d

    def on_tick(self, step: int, clock: dict, news, snapshot_news=None) -> Decision | None:
        """Called once per NEW live tick (after bar `step` closed). Returns a Decision or None (= keep target)."""
        c = self.cfg
        if step >= c.total_steps - c.flatten_bars_before_end:
            if self.flat_sent:
                return None
            self.flat_sent = True
            return Decision(step, 0.0, 1.0, "end-of-session flatten")
        nxt = norm_bar(clock.get("next_bar"))
        if step == 0 and snapshot_news is not None:
            # headlines published before the start are tradable from the first bar; the first order can only follow tick 0
            first = self.expected_bar(0)
            sig, d = self.signal(list(snapshot_news) + list(news or []), first)
            if sig is None:
                return None
            return Decision(step, sig * c.target_fraction, 1.0, f"first-bar signal hit={d.hit} n={d.n_window}")
        cur = norm_bar(clock.get("bar"))
        if self.missed and cur == self.missed:
            # fallback: the day's open decision was missed (batch incomplete at the 19:00 tick) and the headlines arrive one tick
            # late. Trade them one bar late (stress-tested: 1-bar delay keeps Sharpe ~1.9). Only data delivered at this tick is used.
            bar, self.missed = self.missed, None
            sig, d = self.signal(news, bar)
            if sig is not None:
                return Decision(step, sig * c.target_fraction, 1.0, f"LATE batch, 1 bar late: inv_neg={'Y' if d.hit else 'N'} n_pre={d.n_window}")
        if not nxt.endswith("08:00"):
            return None
        if nxt != self.expected_bar(step + 1):
            return None                         # clock disagreement is handled by the caller; never trade on it
        sig, d = self.signal(news, nxt)
        if sig is None:
            self.missed = nxt
            return None
        return Decision(step, sig * c.target_fraction, 1.0, f"inv_neg={'Y' if d.hit else 'N'} n_pre={d.n_window} conflict={d.conflict}")
