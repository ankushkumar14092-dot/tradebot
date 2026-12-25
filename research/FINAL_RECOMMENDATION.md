# Final recommendation - 2026-12-25 (practice challenge archive)

## Verdict
**One strategy survived: INVENTORIES-FLIP.** The evidence supports *further simulated testing* of the bot (e.g. a supervised run on the unscored practice challenge, if you approve it). It does **not** prove a robust edge: statistical significance is marginal (family-wise p = 0.045), the cleanest holdout is only 170 days and was lightly contaminated, and the profit is concentrated in a few long streaks.

## Selected strategy (exact)
* **Signal** (known at the 08:00 open, delivered by the 19:00 tick of the previous day): did a **negative-sentiment INVENTORIES** headline appear in the day's **pre-open window**? Yes -> **LONG**; no (but other pre-open headlines present) -> **SHORT**. Strength, other categories, the intraday/after-close windows and prices are ignored.
* **Entry/exit**: the target is set once per day at the 08:00 open and held open-to-open (same sign next day = no trade). First entry happens after tick 0 (headlines published before the start), one bar late. Flat for the last 3 bars (flatten at step 2037).
* **Sizing**: `floor(0.90 x equity / (25 x price x (1 +/- 2.5 bps)))`, capped at **12 lots** (~52 % of equity; official limit 20 lots / 100 %). Sharpe is insensitive to the cap (2.00-2.11 for 4-20 lots); a smaller cap only lowers drawdown and the number of clips.
* **Risk**: whole-lot rounding; never above official limits; 4 actions per second (< 5); stale entries are not chased after 3 bars; incomplete news batch -> **hold** (late batch within one tick -> trade one bar late); shared account (team position != bot position) -> **no trading**; wrong clock/challenge -> flatten the bot's lots and stop; drawdown > 25 % from the peak (read once per decision) -> flatten and stay flat (a catastrophic guard, not a tuned parameter).

## Candidates
| role | candidate |
|---|---|
| Best overall | INVENTORIES-FLIP (12 lots) |
| Safest | INVENTORIES-FLIP at 4-8 lots (same mean Sharpe ~2.0; worst-block max drawdown 4.3-8.5 % vs 12.8 % at 12 lots) |
| Best news-based | INVENTORIES-FLIP |
| Best price-based | none passed (best was `PRICE high-volume reversal`, mean Sharpe 0.81, fold 5 -0.69) |
| Best hybrid | inventories + gated Thu/Fri overlay: higher folds 1-2 only; **rejected** because the overlay has been inactive since day ~1050 |
| Best simple baseline | Monday-only inventories (all 5 folds Sharpe > 1, but only 34 trades per fold) |
| Rejected | 25 families, reasons in `results/REJECTED_STRATEGIES.csv` |

## Expectation for one 170-day session (if the past relation persists; bootstrap, order-level fills, 12 lots)
Sharpe median 1.8 (10-90 %: 0.1 - 3.4), net return median +10.8 % (10-90 %: +0.4 % - +21.8 %), max drawdown median 5.6 % (90 %: 9.1 %), probability of a negative return 9 %. **If the pattern disappears, expect Sharpe around 0 minus costs: fees alone are about -2.2 % to -2.9 % of equity per 170-day session (~85 completed trades, `FINAL_CANDIDATE_BLOCKS.csv`), plus whatever the market does against the position.**

## Weaknesses to remember
1. Marginal statistical evidence; a decayed precedent in the same data.
2. Concentration: top 5 % of trades = 83 % of profit.
3. Dependence on the live news batch composition: a 30 % rate of wrong daily signals erases the edge.
4. Both legs are needed (long-only 1.17, short-only 1.78 mean Sharpe, each with a ~0 block).
5. Not run against the real server: live news timing, latency and the end-of-session close are unverified.
6. High-volatility days: Sharpe 1.0 vs 2.4.

## What I have NOT done (per your instructions)
No deployment, no connection to the competition server, no credentials, no orders, no autonomous process. Going live needs your explicit approval (`--live --i-have-approval`, bot key from "My bots", see README).

## Compliance
All research used only the supplied historical files of this folder. No live prices or headlines, no other team's data, no simulator/price-generator reconstruction (the local fake exchange only applies the *published* rules to supplied history) and no future information at any decision timestamp (point-in-time tests included). The 23 Dec archive was opened only to compare file hashes. An earlier bot of yours (`muni23_v8.py`) was read for API patterns only; no strategy or parameter was reused. If any item of the live feed handling seems uncertain, ask the organisers first (as their email invites).
