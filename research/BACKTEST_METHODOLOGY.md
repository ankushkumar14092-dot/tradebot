# Backtest methodology

Two independent replay layers, both deterministic and both using only information available at the decision time:

## 1. Research engine (`research/engine.py`)
* Time grid = hourly bars. `E[i]` = exposure target decided with information known at the **open of bar i** (closes of bars < i, headlines with `tradable_from_bar <= i`). The order fills at `open[i]` (= close of bar i-1) at **price x (1 +/- 2.5 bps)**: exactly the documented "order after tick X fills at close of X".
* Lots: `floor(fraction x equity / (25 x ask_or_bid))`, capped (the final config uses 12; the engine's `MAXPOS`), lots are only recalculated when the target changes (as `set_exposure` does). Clips of <= 5 lots are counted (`clips`), reductions/clips never create extra trades. A reversal closes the old position (one completed trade) then opens the new one.
* Costs are tracked separately: gross return = net + fees. Equity is marked at every hourly close; Sharpe uses hourly equity returns (zero while flat), annualised by sqrt(12 x 252) (the organisers' exact annualisation is unpublished; ranking is scale-free). Maximum drawdown, Sortino, Calmar, win rate, profit factor, expectancy, long/short split, consecutive losses, concentration are in `metrics()`.
* Final settlement: a position still open at the end of a window is closed at the final price with a fee.
* Execution stress: `delay=k` bars shifts every target; `fee=m x 2.5 bps`; `sim_rate` models the order-level queue (<= N clips per bar and per window) so large reversals complete a bar or two later, as a rate-limited client would.
* Unit tests (`tests/test_engine_accounting.py`): lot sizing floor/cap/short-at-bid, flat-price round trip = exactly 2 fees and 1 trade, clips and reductions are not trades, reversals = 2 trades, long/short PnL sign, fills at the signal bar's open (not a past price), delay moves fills later, forced liquidation, metric identities.

## 2. Bot-level replay (`bot/replay.py`)
Feeds the **actual bot code path** (`Bot.handle`) with tick/snapshot messages shaped like the documented feed (`step`, `mid`, `news` = headlines tradable at the next bar, `qualifier` clock) built from the history CSVs, against a `FakeExchange` that enforces only the documented rules (<= 5 lots/order, +/-20 lots, 100 % notional, mid +/- 2.5 bps, 5 actions/s on a simulated clock, 429 on excess). It is a **test double of the published rules over supplied history; it does not model, predict or reconstruct the organiser's price generator**. Fault injection: rejections, 429, timeouts before/after the fill, partial fills, hand-traded position, shared account, missing clock.

## Point-in-time discipline
* Features at the open of day d use only headlines tradable <= d 08:00 (`pre_open` window of day d, delivered at the previous 19:00 tick) and no price after the previous close.
* Gating statistics (`gate`) and the selector use trailing windows that end the day before.
* The live strategy and the research signal are tested for **identical long/short sign on all 170 replayed days** (`test_decisions_match_research_signal`).
* Known simplification in the research layer: it assumes an entry at the 08:00 open of day 0 of a block; the live bot enters after tick 0 (one bar late) on the first day only.

## Not covered
Order-book effects, price impact (the guide says every team gets the same price and fills are complete), network latency, server behaviour under load.
