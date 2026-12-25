"""Module 5 - execution. Sends only valid market orders through the documented client (`c.order(side, qty)`,
`c.account()`), never blocks on sleeps, never re-sends an order whose outcome is unknown without re-reading the position.
Works on THIS BOT's lots (`account()['bot']['position']`)."""
from __future__ import annotations

import time
from dataclasses import dataclass

from config import Config
from risk_manager import RateLimiter


class PositionError(RuntimeError):
    pass


@dataclass
class SyncResult:
    position: int
    done: bool
    sent: int = 0
    note: str = ""


def bot_positions(acct, require_bot: bool = True) -> tuple[int, int | None]:
    """(own lots, team net lots). Fails closed on anything unexpected."""
    if not isinstance(acct, dict):
        raise PositionError("account() returned no dict")
    bot, team = acct.get("bot"), acct.get("position")
    if isinstance(bot, dict):
        own = bot.get("position")
    elif not require_bot:
        own = team
    else:
        raise PositionError("no 'bot' block in account(): use a dedicated My-bots key")
    if type(own) is not int or abs(own) > 20:
        raise PositionError(f"invalid bot position {own!r}")
    return own, team if type(team) is int else None


class Executor:
    def __init__(self, client, cfg: Config, log=lambda *a, **k: None, now=time.monotonic):
        self.c, self.cfg, self.log, self.now = client, cfg, log, now
        self.rate = RateLimiter(cfg.rate_actions, cfg.rate_window_s)
        self.clip_limit = cfg.max_order_clip
        self.orders_sent = self.refusals = self.unknowns = 0

    def read(self) -> tuple[int, int | None, dict]:
        a = self.c.account()
        own, team = bot_positions(a, self.cfg.require_bot_key)
        return own, team, a

    def sync(self, goal: int, step: int, deadline_step: int, shared_ok: bool = False) -> SyncResult:
        """Move this bot's position towards `goal` lots. Entries are not chased after `deadline_step`.
        done=False means more orders are needed (rate budget, refusal that may fit smaller, or uncertainty)."""
        c = self.cfg
        try:
            pos, team, _ = self.read()
        except Exception as e:                   # cannot even read: do nothing, retry next tick
            self.log("read_error", step=step, error=type(e).__name__)
            return SyncResult(0, False, 0, "read_error")
        if team is not None and team != pos and not shared_ok:
            self.log("shared_exposure", step=step, own=pos, team=team)
            return SyncResult(pos, True, 0, "shared_exposure: refusing to trade a shared account")
        sent = 0
        while pos != goal:
            if step > deadline_step and pos * goal >= 0 and abs(goal) > abs(pos):
                self.log("entry_expired", step=step, keep=pos)    # never chase a stale entry
                goal = pos
                break
            if self.rate.available(self.now()) <= 0:
                return SyncResult(pos, False, sent, "rate_budget")
            delta = goal - pos
            qty = min(self.clip_limit, abs(delta))
            if pos * goal < 0:                                    # reversal: close the old side first (clean trade booking)
                qty = min(self.clip_limit, abs(pos))
                side = "buy" if pos < 0 else "sell"
            else:
                side = "buy" if delta > 0 else "sell"
            if abs(pos + (qty if side == "buy" else -qty)) > c.max_position_lots:
                return SyncResult(pos, True, sent, "position_limit")
            self.rate.record(self.now())
            self.orders_sent += 1
            self.log("order", step=step, side=side, qty=qty, own=pos, goal=goal)
            try:
                resp = self.c.order(side, qty)
            except Exception as e:
                st = getattr(e, "status", 0)
                if st == 429:
                    self.rate.penalize(self.now(), float(getattr(e, "retry_after", None) or 1.05))
                    self.log("rate_limited", step=step)
                    return SyncResult(pos, False, sent, "429")
                if st in (400, 401, 403, 404, 409, 422):
                    self.refusals += 1
                    self.log("order_refused", step=step, status=st, detail=str(getattr(e, "detail", e))[:120])
                    if qty > 1 and st == 422:
                        self.clip_limit = max(1, qty // 2)        # may fit under a limit: shrink and retry next tick
                        return SyncResult(pos, False, sent, "refused_shrink")
                    return SyncResult(pos, True, sent, f"refused {st}")
                # outcome unknown (timeout / dropped / 5xx): never resend blindly, re-read the position first
                self.unknowns += 1
                self.log("order_unknown", step=step, error=type(e).__name__)
                try:
                    pos2, _, _ = self.read()
                except Exception:
                    return SyncResult(pos, False, sent + 1, "unknown_outcome")
                self.log("reconciled", step=step, before=pos, after=pos2)
                return SyncResult(pos2, pos2 == goal, sent + 1, "reconciled_after_error")
            sent += 1
            filled = resp.get("filled") if isinstance(resp, dict) else None
            if type(filled) is not int or not 0 < filled <= qty:
                pos2, _, _ = self.read()                          # unclear fill: trust only the account
                return SyncResult(pos2, pos2 == goal, sent, "unclear_fill")
            pos += filled if side == "buy" else -filled
            if filled != qty:
                break
        if sent:
            pos, _, _ = self.read()                               # verify against the account
            self.log("verified", step=step, own=pos, goal=goal)
        self.clip_limit = c.max_order_clip
        return SyncResult(pos, pos == goal, sent, "ok")
