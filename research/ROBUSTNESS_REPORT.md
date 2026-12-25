# Robustness report (final configuration: INVENTORIES-FLIP, fraction 0.90, cap 12 lots; `robust_final.py`, `results/ROBUSTNESS_FINAL.csv`)
Six 170-day blocks (days 546-1565); mean / minimum Sharpe across blocks.

| test | mean Sharpe | min block | late-3 net % | worst DD % | verdict |
|---|---|---|---|---|---|
| baseline, ideal fills | 2.07 | 1.41 | +12.5 | 12.8 | ref |
| order-level fills (rate-limited clips) | 2.04 | 1.12 | +11.5 | 12.3 | passes |
| very slow fills (1 clip per bar) | 1.94 | 0.60 | +10.7 | 11.4 | passes (weak block 546) |
| execution delay 1 / 2 / 3 bars | 1.91 / 1.65 / 1.81 | 0.57 / 0.11 / 0.37 | +10.4 / +10.8 / +10.6 | 11.8 / 12.9 / 13.6 | passes, **some blocks fragile** |
| fees x2 / x3 / x4 (5 / 7.5 / 10 bps) | 1.78 / 1.49 / 1.20 | 1.13 / 0.85 / 0.56 | +10.3 / +8.1 / +5.8 | 13.1 / 13.4 / 13.7 | passes to x3 |
| fees x2 + 1 bar delay | 1.62 | 0.27 | +8.2 | 12.1 | marginal in one block |
| long only | 1.17 | -0.48 | +7.5 | 8.1 | needs the short leg |
| short only | 1.78 | 0.08 | +5.0 | 9.9 | needs the long leg |
| lot cap 4 / 8 / 12 / 16 / 20 | 2.00 / 2.04 / 2.07 / 2.10 / 2.11 | 1.37 .. 1.45 | +4.2 .. +20.9 | 4.3 .. 18.5 | Sharpe insensitive to size; DD scales |
| half exposure (6 lots) | 2.00 | 1.40 | +12.4 | 9.4 | passes |
| only headlines with strength >= 0.3 | 1.58 | 0.72 | +6.9 | 9.2 | worse: strength carries no information |
| placebo categories (8, negative pre-open) | -0.60 .. +0.54 | down to -2.33 | all <= +0.7 | up to 33 | pass (no effect) |
| placebo: INVENTORIES positive / after-close | 0.42 / 0.02 | -1.94 / -3.16 | | 34 / 26 | pass (specific) |
| negated rule | -2.35 | -3.49 | -17.0 | 39.7 | as expected |
| 10 / 20 / 30 % of signals randomly flipped | 1.64 / 1.26 / 0.55 | 0.99 / 0.59 / 0.08 | | | degrades gracefully; **a 30 % error rate (e.g. a late/missing batch treated wrongly) removes the edge** |
| signal circularly time-shifted (200 draws) | -0.24 | -0.74 | | | 0/200 reach the actual mean Sharpe |

## Regimes and concentration (last 510 days, order-level fills)
* Volatility: Sharpe **2.35 in low-vol** days vs **1.03 in high-vol** days (20-day sd above/below median). Trend: 2.48 in falling markets (60-day), 1.05 in rising.
* By calendar year: 2025 Sharpe 1.43, 2026 2.01. By weekday mean PnL (bps): Mon 11.4, Tue 2.8, Wed 5.6, Thu 10.4, Fri -1.0.
* **Concentration (weakness):** the top 5 % of trades (13 of 258) account for **83 %** of total profit (profit without them: 60 k of 347 k USD, still positive). Removing the best 1/5/10 days of 510: Sharpe 1.54 / 1.23 / 0.90. The best 170-day block holds 58 % of the log-return. The edge is real in sign but lumpy: long runs of one signal direction (multi-day holds) generate most of the P&L.
* Bootstrap (5-day blocks, 5,000 draws) of the last 510 days: Sharpe 95 % interval **0.31 - 3.14** (median 1.74), P(Sharpe <= 0) = 0.8 %. Draws of one 170-day session: Sharpe 10/50/90 % = **0.11 / 1.76 / 3.35**, net return 0.4 % / 10.8 % / 21.8 %, max drawdown median 5.6 %, 90 % 9.1 %, 99 % 13.4 %, **P(net < 0) = 9 %**. These assume the past relation persists; they say nothing about regime change.
* Minimum trade count per block 74 (>> the 8 needed).

## Multiple-testing
See OVERFITTING_AUDIT: ~16,500 test statistics on the discovery data; the broad scans show no excess over chance; the selected rule's family-wise p = 0.045.

## Failures / limits found
* Delay of 2 bars: Sharpe 0.11 in block 546-716 (the weakest block). With 170-day blocks (Sharpe s.e. ~1) this may be noise, but it shows a late entry can matter in a bad block; the bot's late-batch fallback trades at most 1 bar late (Sharpe 1.91 mean, min 0.57 in the delay test).
* Strength filter hurts; the rule must not be "improved" with headline strength.
* If more than ~30 % of daily signals are wrong (e.g. the live batch composition differs from history) the strategy has no edge.
