# Chronological validation

## Scheme
1,566 days exist (the 510/170/170 scheme fits five times): fold k (k = 0..4) uses train days [36+170k, 546+170k), validation [546+170k, 716+170k), test [716+170k, 886+170k). The five **test** blocks cover days 716-1565 (2023-09-13 .. 2026-12-15), no shuffling. For parameterised families the grid point is chosen by validation Sharpe among those with positive training Sharpe, frozen, then tested (`walkforward.py`, 26 families, 172 configurations, 860 evaluations, `results/EXPERIMENT_LOG.csv`, `results/FOLD_RESULTS.csv`).

**Important limitation (see OVERFITTING_AUDIT):** the *rules* (not their parameters) were discovered by scanning all days < 1396, so test folds 1-4 are chronological but **not independent of rule discovery**. Only fold 5 (days 1396-1565, 2026-04-22 .. 2026-12-15) was excluded from every scan; but it was looked at when choosing between near-identical variants of the final rule (long-weight 0/0.5/1.0) and for robustness, so it is a *lightly contaminated* holdout, not a pristine one.

## Selected rule per fold (INVENTORIES-FLIP, no fitted parameters, lot cap 12, order-level fills)
| fold | test period | days | Sharpe (order-level / ideal) | net % | max DD % | trades |
|---|---|---|---|---|---|---|
| 1 | 2023-09-13 .. 2024-05-07 | 716-886 | 3.31 / 3.25 | +32.2 | 5.9 | 83 |
| 2 | 2024-05-08 .. 2024-12-31 | 886-1056 | 2.12 / 1.67 | +13.8 | 6.6 | 81 |
| 3 | 2025-01-01 .. 2025-08-26 | 1056-1226 | 1.35 / 1.41 | +9.3 | 8.7 | 87 |
| 4 | 2025-08-27 .. 2026-04-21 | 1226-1396 | 1.12 / 1.59 | +7.6 | 6.8 | 84 |
| 5 | 2026-04-22 .. 2026-12-15 | 1396-1566 | 3.09 / 2.66 | +17.6 | 5.3 | 89 |
(`results/FINAL_CANDIDATE_BLOCKS.csv`; block 546-716 before the folds: 1.22 / 1.85.) All five folds positive, minimum Sharpe 1.12. Over the last 510 days (order-level fills): net **+34.7 %**, gross +41.3 %, costs 6.6 %, Sharpe **1.70**, Sortino 2.47, max DD 8.7 %, Calmar 1.83, 258 completed trades, win rate 57 %, profit factor 1.47, expectancy +1,343 USD/trade, avg win 7,340 vs avg loss -6,599, longest losing streak 6 trades, long PnL 221 k vs short PnL 125 k USD (`results/TRADE_LOG.csv`).
Hourly Sharpe uncertainty: a single 170-day block has a Sharpe standard error of about 1, so the spread 1.1-3.3 across folds is consistent with a true Sharpe near 2.

## All families (mean test Sharpe over 5 folds; `results/STRATEGY_COMPARISON.csv`)
| family | folds 1-4 | fold 5 | min fold | verdict |
|---|---|---|---|---|
| HYBRID inventories + gated Thu/Fri | 3.88 | 2.68 | 1.10 | rejected: the gain over the plain rule comes from folds 1-2 (Thu/Fri rules still active); in folds 3-5 the overlay trades 1/0/0 days, so it equals the plain rule; more complexity and a decayed component |
| HYBRID inventories + gated Thu/Fri + vol target | 3.93 | 2.35 | 0.91 | rejected (same + no vol-target benefit) |
| HYBRID gated news + vol target / + alternation | 4.24 / 4.18 | 0.68 / 0.33 | 0.50 / 0.33 | rejected: fold 5 ~0.5 |
| NEWS Mon+Thu+Fri fixed / gated | 4.01 / 3.81 | -0.02 / 0.33 | -0.02 / -0.08 | rejected: decayed |
| NEWS Thu+Fri fixed | 3.67 | -0.95 | -0.95 | rejected: decayed |
| NEWS adaptive selector | 3.60 | 0.60 | 0.02 | rejected: 17-60 trades per fold |
| **NEWS inventories all days (selected, +-1)** | 1.80 | 1.60 (3.09 order-level, final config) | 0.10 (validation-chosen long-weight variants) / 1.12 (final rule) | **selected** |
| NEWS Mon inventories fixed | 1.65 | 1.07 | 1.07 | works but 34 trades/fold; dominated |
| PRICE high-volume reversal | 1.18 | -0.69 | -0.69 | rejected |
| PRICE momentum / reversal / breakout / intraday trend / gated alternation / vol-target momentum | -0.82 / -1.41 / -1.02 / 0.29 / -0.87 / -0.24 | 0.42 / 1.18 / 0.45 / -1.69 / -1.79 / -2.19 | all < -1.3 | rejected |
| NEWS naive sentiment, BASE long only | -0.69, -0.61 | -1.46, 0.85 | -1.93, -2.25 | rejected |

Why the selected rule is **not** the top row: the mean-Sharpe ranking is dominated by the Thursday/Friday rules that stopped working around day 1050 (and were discovered on the data they are "tested" on). The user brief asks not to select the highest in-sample figure and to reject regime-dependent rules; the plain inventories rule is the only component positive in every block. This is a judgement call and is flagged in FINAL_RECOMMENDATION. A reader preferring the top-ranked hybrid would get essentially the same trades in the current regime.
