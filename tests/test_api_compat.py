"""The bot driven through the REAL official muniquant_client.Client over a mocked HTTP transport (no network).
Checks response shapes, exception classes (Rejected 422, RateLimited 429, ServerUnavailable) and bot-key semantics."""
import json
import sys
import httpx
import pytest
from dataclasses import replace
from conftest import ROOT
sys.path.insert(0, str(ROOT))
from muniquant_client import Client            # noqa: E402  (the organiser's file, untouched)
from config import DEFAULT                      # noqa: E402
from main import Bot                            # noqa: E402
from replay import tick_stream                  # noqa: E402


class Server:
    def __init__(self):
        self.pos, self.cash, self.mid, self.mode, self.calls = 0, 1e6, 1736.0, None, []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        assert req.headers["x-api-key"] == "TESTKEY"
        if req.url.path == "/account":
            return httpx.Response(200, json={"equity": self.cash + self.pos * 25 * self.mid, "position": self.pos, "cash": self.cash,
                                             "max_clip": 5, "position_limit": 20, "bot": {"position": self.pos, "active": True}})
        if req.url.path == "/orders":
            b = json.loads(req.content)
            self.calls.append(b)
            if self.mode == "reject":
                return httpx.Response(422, json={"detail": "position limit"})
            if self.mode == "429":
                self.mode = None
                return httpx.Response(429, json={"detail": "slow down"}, headers={"Retry-After": "0.01"})
            if self.mode == "net":
                self.mode = None
                raise httpx.ConnectError("boom")
            d = b["qty"] if b["side"] == "buy" else -b["qty"]
            self.pos += d
            self.cash -= d * 25 * self.mid * (1 + (0.00025 if d > 0 else -0.00025))
            return httpx.Response(200, json={"order_id": 1, "filled": b["qty"], "resting": 0, "fills": []})
        return httpx.Response(404, json={"detail": "nf"})


def mk(srv):
    http = httpx.Client(transport=httpx.MockTransport(srv), base_url="http://x")
    return Client("http://x", "TESTKEY", http=http, sleep=lambda s: None)


def test_orders_through_real_client_and_rate_and_network_errors():
    from execution import Executor
    srv = Server(); c = mk(srv)
    ex = Executor(c, DEFAULT, now=lambda: 0.0)
    assert ex.sync(7, 0, 99).done and srv.pos == 7 and all(b["type"] == "market" and "request_id" in b and b["qty"] <= 5 for b in srv.calls)
    srv.mode = "429"
    assert ex.sync(9, 1, 99).done and srv.pos == 9               # client waits/retries the 429 itself (nothing changed server side)
    srv.mode = "net"
    r = ex.sync(11, 2, 99)                                        # network error: client retries with the same request_id
    assert srv.pos == 11 and r.done


def test_rejected_maps_to_status_422_and_bot_stays_safe():
    from execution import Executor
    srv = Server(); srv.mode = "reject"; c = mk(srv)
    ex = Executor(c, DEFAULT, now=lambda: 0.0)
    for s in range(5):
        r = ex.sync(8, s, 99)
    assert srv.pos == 0 and ex.refusals >= 1 and len(srv.calls) < 20


def test_full_bot_loop_with_real_client(hist):
    p, n = hist
    start = 1396
    cfg = replace(DEFAULT, session_start_date=p[start * 12]["timestamp"][:10], session_days=15)
    srv = Server(); c = mk(srv)
    t = [0.0]
    bot = Bot(c, cfg, now=lambda: t[0]); bot.start()
    for m in tick_stream(p, n, start, 15):
        if m["type"] == "tick":
            srv.mid = m["mid"]; t[0] += .5
        bot.handle(m)
    assert srv.pos == 0 and bot.stats["decisions"] == 16 and len(srv.calls) > 0
