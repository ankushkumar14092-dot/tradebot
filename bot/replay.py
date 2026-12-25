"""Historical replay + fault-injecting fake exchange. Drives the SAME Bot.handle path as the live feed.
Not used in live mode. The exchange implements only what the bot uses: account(), order(), documented rules
(clip<=5, |pos|<=20, value<=100% equity, fill = mid +- 2.5 bps, <=5 actions/s on a simulated clock)."""
from __future__ import annotations

import csv
import math
from collections import defaultdict, deque
from dataclasses import replace
from pathlib import Path

from config import DEFAULT, Config


class FakeAPIError(Exception):
    def __init__(self, status: int, detail: str = "", retry_after: float | None = None):
        super().__init__(f"HTTP {status}: {detail}")
        self.status, self.detail, self.retry_after = status, detail, retry_after


class FakeExchange:
    def __init__(self, cfg: Config = DEFAULT, cash: float = 1_000_000.0):
        self.cfg, self.cash, self.pos, self.mid, self.t = cfg, cash, 0, 0.0, 0.0
        self.team_extra = 0                                 # other users' lots on the shared account
        self.acts, self.orders, self.closed, self.cost = deque(), [], [], 0.0
        self.base = cash
        # fault injection (counters consumed by order())
        self.reject_next = self.rate_limit_next = self.timeout_before_fill = self.timeout_after_fill = self.partial_next = 0
        self.no_bot_block = False
        self.rate_hits = 0
        self.account_fails = 0

    def now(self) -> float:
        return self.t

    def equity(self) -> float:
        return self.cash + self.pos * self.cfg.lot_tonnes * self.mid

    def account(self) -> dict:
        if self.account_fails:
            self.account_fails -= 1
            raise FakeAPIError(0, "no answer")
        a = {"equity": self.equity(), "position": self.pos + self.team_extra, "cash": self.cash, "max_clip": self.cfg.max_order_clip,
             "position_limit": self.cfg.max_position_lots}
        if not self.no_bot_block:
            a["bot"] = {"position": self.pos, "active": True}
        return a

    def order(self, side: str, qty: int) -> dict:
        c = self.cfg
        while self.acts and self.t - self.acts[0] >= 1.0:
            self.acts.popleft()
        if len(self.acts) >= c.max_actions_per_second or self.rate_limit_next:
            self.rate_limit_next = max(0, self.rate_limit_next - 1)
            self.rate_hits += 1
            raise FakeAPIError(429, "rate limit", 1.0)
        self.acts.append(self.t)
        if side not in ("buy", "sell") or type(qty) is not int or not 1 <= qty <= c.max_order_clip:
            raise FakeAPIError(422, "bad order")
        if self.reject_next:
            self.reject_next -= 1
            raise FakeAPIError(422, "refused by server")
        if self.timeout_before_fill:
            self.timeout_before_fill -= 1
            raise FakeAPIError(0, "timeout (order not executed)")
        d = qty if side == "buy" else -qty
        if abs(self.pos + d) > c.max_position_lots:
            raise FakeAPIError(422, "position limit")
        if abs(self.pos + d) * c.lot_tonnes * self.mid > self.equity() * c.max_exposure + 1e-6:
            raise FakeAPIError(422, "capital limit")
        fill = qty
        if self.partial_next:
            self.partial_next -= 1
            fill = max(1, qty - 1)
            d = fill if side == "buy" else -fill
        fee = fill * c.lot_tonnes * self.mid * c.fee_per_side
        old = self.pos
        self.cash -= d * c.lot_tonnes * self.mid + fee
        self.cost += fee
        self.pos += d
        self.orders.append((self.t, side, fill))
        if old and old * self.pos <= 0:                      # position closed or reversed -> one completed trade
            v = self.cash + self.pos * c.lot_tonnes * self.mid
            self.closed.append(v - self.base)
            self.base = v
        if self.timeout_after_fill:
            self.timeout_after_fill -= 1
            raise FakeAPIError(0, "timeout (order WAS executed)")
        return {"filled": fill, "resting": 0}


def load_history(root) -> tuple[list[dict], dict]:
    root = Path(root)
    with open(root / "prices_hourly.csv", newline="") as f:
        prices = list(csv.DictReader(f))
    news = defaultdict(list)
    with open(root / "news.csv", newline="") as f:
        for r in csv.DictReader(f):
            r["strength"] = float(r["strength"])
            news[r["tradable_from_bar"]].append(r)
    return prices, news


def tick_stream(prices, news, start_idx: int, days: int, bars: int = 12):
    """Messages exactly as the documented live feed would deliver them for a session starting at day `start_idx`."""
    off = start_idx * bars
    n = days * bars
    first = prices[off]["timestamp"]
    yield {"type": "snapshot", "state": "ready",
           "news": [dict(x, step=-1) for x in news.get(first, [])]}
    for s in range(n):
        row = prices[off + s]
        nxt = prices[off + s + 1]["timestamp"] if off + s + 1 < len(prices) else None
        yield {"type": "tick", "step": s, "mid": float(row["close"]), "state": "running",
               "news": [dict(x) for x in news.get(nxt, [])] if nxt else [],
               "qualifier": {"bar": row["timestamp"], "next_bar": nxt, "weekday": row["weekday"]}}
    yield {"type": "finished"}


def run_replay(prices, news, start_idx: int, days: int = 170, cfg: Config | None = None, hook=None, fx: FakeExchange | None = None,
              messages=None) -> dict:
    """hook(step, fx, msg) may inject faults before each tick. Returns metrics + per-bar equity path."""
    from main import Bot  # local import: main imports this module lazily
    bars = DEFAULT.bars_per_day
    cfg = cfg or replace(DEFAULT, session_start_date=prices[start_idx * bars]["timestamp"][:10], session_days=days)
    fx = fx or FakeExchange(cfg)
    bot = Bot(fx, cfg, now=fx.now)
    bot.start()
    eq, pos = [fx.cash], []
    seen_ticks, max_step = 0, -1
    for msg in (messages if messages is not None else tick_stream(prices, news, start_idx, days, bars)):
        if msg.get("type") == "tick" and not msg.get("recovered") and isinstance(msg.get("mid"), (int, float)):
            fx.mid = float(msg["mid"])
        new_tick = msg.get("type") == "tick" and type(msg.get("step")) is int and msg["step"] > max_step
        if new_tick:
            max_step = msg["step"]
            fx.t += 0.5                                      # simulated wall clock: one bar per 0.5 s, only for NEW steps
        if hook and msg.get("type") == "tick":
            hook(msg.get("step"), fx, msg)
        bot.handle(msg)
        if new_tick and not msg.get("recovered"):
            eq.append(fx.equity())
            pos.append(fx.pos)
            seen_ticks += 1
    rets = [b / a - 1 for a, b in zip(eq, eq[1:])]
    m = sum(rets) / max(1, len(rets))
    sd = math.sqrt(sum((r - m) ** 2 for r in rets) / max(1, len(rets)))
    w, hi, dd = 1.0, 1.0, 0.0
    for r in rets:
        w *= 1 + r
        hi = max(hi, w)
        dd = max(dd, 1 - w / hi)
    return {"net_pct": 100 * (fx.equity() / 1_000_000 - 1), "sharpe_hourly_ann": (m / sd * math.sqrt(12 * 252)) if sd else 0.0,
            "max_dd_pct": 100 * dd, "completed_trades": len(fx.closed), "orders": len(fx.orders), "cost_usd": fx.cost,
            "final_pos": fx.pos, "decisions": bot.stats["decisions"], "equity": eq, "pos": pos, "bot": bot, "fx": fx}
