"""Entry point + orchestration (Module 1 data intake, Module 6 evaluation).

OFFLINE (default, safe):   python main.py --replay [--start-day 1396] [--days 170]
LIVE (needs explicit approval, never started by the research pipeline):
    export MUNIQUANT_BOT_KEY=<key from My bots>   # or you are prompted (hidden)
    python main.py --live --server https://qualifier.muniquant.org --i-have-approval
The official template's `run(url, key)` shape is kept: `from main import run`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from config import DEFAULT, Config                       # noqa: E402
from execution import Executor  # noqa: E402
from news_processor import norm_bar                       # noqa: E402
from risk_manager import RiskManager                      # noqa: E402
from strategy import InventoriesFlip                      # noqa: E402


class ClockMismatch(RuntimeError):
    pass


class Journal:
    """JSON-lines decision log. Never contains keys."""

    def __init__(self, directory: str | Path | None = None, echo: bool = True):
        self.f, self.echo, self.path = None, echo, None
        if directory:
            Path(directory).mkdir(parents=True, exist_ok=True)
            self.path = Path(directory) / ("bot-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl")
            self.f = open(self.path, "a", buffering=1)

    def __call__(self, event: str, **data) -> None:
        line = json.dumps({"t": datetime.now().isoformat(timespec="milliseconds"), "event": event, **data}, default=str)
        if self.f:
            self.f.write(line + "\n")
        if self.echo and event not in ("tick", "order", "verified"):
            print(event, " ".join(f"{k}={v}" for k, v in data.items()), flush=True)


class StateStore:
    """Tiny crash-safe state (atomic replace) so a restart keeps the drawdown peak and the halt flag."""

    def __init__(self, path: str | Path | None):
        self.path = Path(path) if path else None

    def load(self, start_date: str) -> dict:
        try:
            s = json.loads(self.path.read_text()) if self.path and self.path.exists() else {}
        except (OSError, ValueError):
            s = {}
        return s if s.get("session_start_date") == start_date else {}

    def save(self, state: dict) -> None:
        if not self.path:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        os.replace(tmp, self.path)


class Bot:
    def __init__(self, client, cfg: Config = DEFAULT, log=None, store: StateStore | None = None, now=time.monotonic):
        self.c, self.cfg = client, cfg
        self.log = log or Journal(None, echo=False)
        self.store = store or StateStore(None)
        self.strategy = InventoriesFlip(cfg)
        self.exec = Executor(client, cfg, self.log, now)
        self.risk = RiskManager(cfg)
        self.last_step = -1
        self.snapshot_news: list | None = None
        self.goal: int | None = None          # whole-lot target of the open decision
        self.goal_step = -1
        self.pending = False                  # orders still needed for the current goal
        self.sizing_dec = None                # decision waiting for a successful account read
        self.finished = False
        self.stats = {"decisions": 0, "ticks": 0, "recovered": 0, "duplicates": 0, "skipped": 0, "completed_trades": 0}
        self._last_pos = 0
        self.equity_log: list[tuple[int, float]] = []

    # ---- lifecycle -------------------------------------------------------------------------------------------
    def start(self) -> None:
        own, team, a = self.exec.read()
        st = self.store.load(self.cfg.session_start_date)
        self.risk = RiskManager(self.cfg, float(st.get("peak_equity", 0.0)), bool(st.get("halted", False)))
        self.risk.update_equity(a.get("equity"))
        self._last_pos = own
        self.log("preflight", own=own, team=team, equity=a.get("equity"), halted=self.risk.halted, restored=bool(st))
        if team is not None and team != own:
            self.log("warning", msg="team position differs from this bot's: another bot/user is trading; bot will not trade")

    def _save(self) -> None:
        self.store.save({"session_start_date": self.cfg.session_start_date, "peak_equity": self.risk.peak,
                         "halted": self.risk.halted, "last_decision_step": self.goal_step, "goal": self.goal})

    # ---- message handling -------------------------------------------------------------------------------------
    def handle(self, msg: dict) -> None:
        if not isinstance(msg, dict):
            return
        kind = msg.get("type")
        if kind == "snapshot":
            if msg.get("state") == "ready":
                self.snapshot_news = [n for n in msg.get("news", []) if isinstance(n, dict) and n.get("step") == -1]
            self.log("snapshot", state=msg.get("state"), pre_start_headlines=len(self.snapshot_news or []))
            return
        if kind == "hello":
            self.log("hello", state=msg.get("state"))
            return
        if kind == "finished":
            self._finish()
            return
        if kind != "tick":
            return
        self.stats["ticks"] += 1
        step = msg.get("step")
        if type(step) is not int or not 0 <= step < self.cfg.total_steps:
            self.stats["skipped"] += 1
            self.log("bad_step", step=step)
            return
        if step <= self.last_step:
            self.stats["duplicates"] += 1               # duplicate / replayed callback: safe no-op
            return
        recovered = msg.get("recovered") is True
        clock = msg.get("qualifier") if isinstance(msg.get("qualifier"), dict) else {}
        expected = self.strategy.expected_bar(step)
        actual = norm_bar(clock.get("bar"))
        if not recovered and actual and actual != expected:
            self._abort_clock(step, actual, expected)
        self.last_step = step
        if recovered:
            self.stats["recovered"] += 1                 # old tick after a reconnect: never trade on it
            self.log("recovered_tick", step=step)
            return
        mid = msg.get("mid")
        if isinstance(mid, bool) or not isinstance(mid, (int, float)) or not math.isfinite(mid) or mid <= 0 or not actual:
            self.stats["skipped"] += 1
            self.log("invalid_tick", step=step, mid=mid, clock=bool(actual))
            return
        if msg.get("state") in ("paused", "ready", "finished"):
            return
        self.log("tick", step=step, bar=actual, mid=mid, headlines=len(msg.get("news") or []))
        dec = self.strategy.on_tick(step, clock, msg.get("news") or [], self.snapshot_news if step == 0 else None)
        if dec is not None:
            self.stats["decisions"] += 1
            self.sizing_dec = dec
            self.log("decision", step=step, target_fraction=dec.target_fraction, reason=dec.reason)
        if self.sizing_dec is not None:
            self._size(self.sizing_dec, mid, step)
        if self.pending and self.goal is not None:
            res = self.exec.sync(self.goal, step, self.goal_step + self.cfg.entry_window_bars)
            self.pending = not res.done
            if res.sent or not res.done:
                self.log("sync", step=step, position=res.position, goal=self.goal, done=res.done, note=res.note)
            self._count_trades(res.position)

    def _size(self, dec, mid: float, step: int) -> None:
        try:
            own, team, a = self.exec.read()
        except Exception as e:
            self.log("size_read_error", step=step, error=type(e).__name__)
            if step > dec.step + self.cfg.entry_window_bars:
                self.sizing_dec = None
            return
        self.sizing_dec = None
        halted_before = self.risk.halted
        self.risk.update_equity(a.get("equity"))
        if self.risk.halted and not halted_before:
            self.log("DRAWDOWN_HALT", step=step, equity=a.get("equity"), peak=self.risk.peak)
        self.equity_log.append((step, float(a.get("equity") or 0)))
        self.goal = self.risk.target_lots(dec.target_fraction, mid, a.get("equity"), a.get("position_limit"))
        self.goal_step, self.pending = step, True
        self.log("target", step=step, goal_lots=self.goal, own=own, equity=a.get("equity"))
        self._save()

    def _count_trades(self, pos: int) -> None:
        if self._last_pos != 0 and pos * self._last_pos <= 0:
            self.stats["completed_trades"] += 1
        self._last_pos = pos

    def _abort_clock(self, step, actual, expected) -> None:
        self.risk.halted = True
        self._save()
        self.log("CLOCK_MISMATCH", step=step, actual=actual, expected=expected)
        try:
            self.exec.sync(0, step, step, shared_ok=False)   # flatten this bot only, then stop
        finally:
            raise ClockMismatch(f"live clock {actual} != expected {expected}: wrong challenge or start date; stopped")

    def _finish(self) -> None:
        self.finished = True
        try:
            own, team, a = self.exec.read()
            self.log("finished", own=own, team=team, equity=a.get("equity"), **self.stats)
            if own:
                self.log("warning", msg="bot still holds lots at session end (server closes them at the last price)")
        except Exception as e:
            self.log("finished", error=type(e).__name__, **self.stats)


# ---- live -----------------------------------------------------------------------------------------------------------
def _official_client():
    here = HERE
    for p in [here, *here.parents]:
        if (p / "muniquant_client.py").is_file():
            sys.path.insert(0, str(p))
            break
    from muniquant_client import Client
    return Client


def run(url: str, key: str, cfg: Config = DEFAULT) -> None:
    """Template-compatible entry. Streams the official feed through Bot.handle."""
    Client = _official_client()
    log = Journal(HERE / cfg.log_dir)
    print("log:", log.path, flush=True)
    with Client(url, key, timeout=3.0) as c:
        bot = Bot(c, cfg, log, StateStore(HERE / cfg.state_file))
        bot.start()
        print("connected, waiting for the session ...", flush=True)
        try:
            for msg in c.stream(idle_timeout=30, give_up_after=90):
                bot.handle(msg)
                if bot.finished:
                    break
        except KeyboardInterrupt:
            log("interrupted", note="verify the bot position in My bots")
            raise


def _env_file_key() -> str:
    """Key from bot/.env (KEY=value lines); empty string if missing/blank. Never logged."""
    try:
        for line in (HERE / ".env").read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == "MUNIQUANT_BOT_KEY":
                return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replay", action="store_true", help="offline historical replay (default mode)")
    ap.add_argument("--start-day", type=int, default=1396, help="history day index where the replayed session starts")
    ap.add_argument("--days", type=int, default=170)
    ap.add_argument("--data", default=str(HERE.parents[2]), help="folder with prices_hourly.csv / news.csv")
    ap.add_argument("--live", action="store_true", help="connect to the competition server (requires --i-have-approval)")
    ap.add_argument("--i-have-approval", action="store_true", help="explicit confirmation that the owner approved a live run")
    ap.add_argument("--server", default="https://qualifier.muniquant.org")
    a = ap.parse_args(argv)
    if a.live:
        if not a.i_have_approval:
            print("Refusing to go live without --i-have-approval (owner approval required).", file=sys.stderr)
            return 2
        key = os.environ.get("MUNIQUANT_BOT_KEY") or _env_file_key() or __import__("getpass").getpass("Bot key (hidden): ").strip()
        run(a.server, key)
        return 0
    from replay import load_history, run_replay
    prices, news = load_history(a.data)
    r = run_replay(prices, news, a.start_day, a.days)
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ("equity", "pos", "bot", "fx")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
