"""Module 4 - risk management. Validates and sizes targets; owns the drawdown halt and the action-rate limiter."""
from __future__ import annotations

import math
from collections import deque

from config import Config


def _num(x) -> bool:
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x)


class RiskManager:
    def __init__(self, cfg: Config, peak_equity: float = 0.0, halted: bool = False):
        self.cfg, self.peak, self.halted = cfg, peak_equity, halted

    def update_equity(self, equity) -> bool:
        """Track the high-water mark; True when the drawdown halt is (now) active. Sticky once set."""
        if not _num(equity) or equity <= 0:
            return self.halted
        self.peak = max(self.peak, equity)
        if not self.halted and self.peak > 0 and 1 - equity / self.peak > self.cfg.max_drawdown:
            self.halted = True
        return self.halted

    def target_lots(self, fraction: float, mid, equity, account_limit=None) -> int:
        """Signed whole-lot target after every limit, rounded toward zero. Any invalid input -> 0 (flat)."""
        c = self.cfg
        if self.halted or not fraction or not _num(mid) or not _num(equity) or mid <= 0 or equity <= 0:
            return 0
        limit = account_limit if type(account_limit) is int and account_limit > 0 else c.max_position_lots
        f = max(-1.0, min(1.0, fraction))
        quote = mid * (1 + math.copysign(c.fee_per_side, f))
        by_budget = math.floor(abs(f) * equity / (c.lot_tonnes * quote))
        by_exposure = math.floor(c.max_exposure * equity / (c.lot_tonnes * quote))
        n = min(by_budget, by_exposure, c.lot_cap, c.max_position_lots, limit)
        return int(math.copysign(max(n, 0), f))


class RateLimiter:
    """Sliding window kept below the official 5 actions per second (team-wide)."""

    def __init__(self, max_actions: int, window_s: float):
        self.max, self.window, self.t = max_actions, window_s, deque()

    def available(self, now: float) -> int:
        while self.t and now - self.t[0] >= self.window:
            self.t.popleft()
        return self.max - len(self.t)

    def record(self, now: float) -> None:
        self.t.append(now)

    def penalize(self, now: float, seconds: float) -> None:
        """Server said 429: treat the window as full for `seconds`."""
        self.t.clear()
        for _ in range(self.max):
            self.t.append(now + max(0.0, seconds) - self.window)
