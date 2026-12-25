"""Central configuration. Every value is either an OFFICIAL rule (AI_BOT_GUIDE.md section 3, README.md) or a value
fixed by the research in research/ (marked RESEARCH). Nothing here is tuned to chase a return target.
Risk settings can be changed without touching strategy code."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # ---- OFFICIAL competition rules (verified in AI_BOT_GUIDE.md / client source) ----
    session_start_date: str = "2026-12-16"   # first live day = next trading day after the last history day (2026-12-15)
    bars_per_day: int = 12                   # 08:00 .. 19:00
    session_days: int = 170
    lot_tonnes: int = 25
    max_position_lots: int = 20              # +/-20 lots per account
    max_order_clip: int = 5                  # lots per order
    fee_per_side: float = 0.00025            # 2.5 bps
    max_exposure: float = 1.00               # position value <= 100 % of equity
    max_actions_per_second: int = 5          # team-wide order actions

    # ---- RESEARCH: validated strategy (INVENTORIES-FLIP, see research/FINAL_RECOMMENDATION.md) ----
    signal_window: str = "pre_open"
    signal_category: str = "INVENTORIES"
    signal_sentiment: str = "negative"       # presence -> LONG, absence (other pre_open news present) -> SHORT
    target_fraction: float = 0.90            # fraction of equity before the lot cap
    lot_cap: int = 12                        # lots actually used (< official 20): same Sharpe in tests, lower DD, faster fills

    # ---- RISK / EXECUTION SAFETY (engineering choices, documented in README) ----
    max_drawdown: float = 0.25               # catastrophic stop: flatten and halt (not a tuned alpha parameter)
    rate_actions: int = 4                    # stay below the official 5 per second
    rate_window_s: float = 1.05
    entry_window_bars: int = 3               # never chase an entry later than this many bars after its decision
    flatten_bars_before_end: int = 3         # go flat at the decision tick this many steps before the last tick
    require_bot_key: bool = True             # per-bot position semantics (guide section 6)
    state_file: str = "state.json"
    log_dir: str = "logs"

    @property
    def total_steps(self) -> int:
        return self.bars_per_day * self.session_days


DEFAULT = Config()
