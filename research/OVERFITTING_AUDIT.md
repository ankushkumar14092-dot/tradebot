# Overfitting audit (independent, adversarial)

## Hypotheses and parameter combinations tracked
| search | statistics computed | on which days | expected false |t|>thr | observed |
|---|---|---|---|---|
| scan1: calendar, price-sign, intraday-segment, news presence/absence, headline->close | 2,205 | < 1396 | 6.0 above |t|=3 | 46 (the two Thu/Fri rules, intraday continuation, inventories) |
| scan2: 12,828 conditional rules (calendar, lagged-price, momentum, bar-to-bar, news count/net/strength, event windows) | 12,828 | 1050-1395 | 6.5 above 3.5 | **5** (Bonferroni 5 % needs 4.62: none) |
| presence tables (3 eras x 5 weekdays x 36 rules; windowed variant) | 540 + 709 | < 1396 | | Fri-ENERGY, Thu-SUPPLY, INVENTORIES |
| family-wise permutation for the selected rule | 184 rules x 1,000 shuffles | < 1396 | | **p = 0.045** (95 % crit. |t| = 4.28; observed 4.35) |
| strategy grid | 172 configurations x 5 folds = 860 | rolling | | `results/EXPERIMENT_LOG.csv` |
| variants of the final rule | 17 | 546-1565 | | long-weight, gating, vol-target, Mon-only... |
| robustness tests | 34 x 6 blocks | 546-1565 | | ROBUSTNESS_FINAL.csv |
| diagnostic rescan with the holdout visible (scan3, 13,885) | not used for selection | all | | confirmed no new rule; only strengthened 69-day reversal (still below Bonferroni) |
Total test statistics on the discovery data: **about 16,500**, plus 860 fold evaluations. The broad scans show **no excess of significant results over chance** (5 vs 6.5). Only the news *presence* family (where the signal is structured) contains survivors.

## Honest contamination ledger
1. **Rule discovery used days < 1396**; folds 1-4 are chronological but not independent of discovery. Their positive results therefore cannot be counted as clean out-of-sample evidence.
2. **Days 1396-1565 (fold 5)** were excluded from scan1/scan2 and from the permutation test, but were viewed when comparing variants (long-weight 0 / 0.5 / 1.0, gating, vol-target, Mon-only) and in robustness blocks. The variants differ little, the final choice is the simplest (parameter-free) one, and no parameter was fitted on this block, so the contamination is mild, not zero.
3. The Thursday/Friday rules (t ~ 10) were *much* stronger than the inventories rule (t = 4.35) in discovery and then decayed. Strong in-sample significance did not predict persistence; the inventories rule was preferred because of **persistence across blocks**, which is also a post-hoc criterion. Its persistence (9 of 9 blocks positive, t 0.7-2.7) is the best available evidence, but with ~150 headline-day observations per block no single block is significant.
4. Statistical strength is thin: discovery p = 0.045 after family correction; holdout contrast t = 2.38 (one pre-specified hypothesis -> two-sided p ~ 0.017; if one counts the 3 variants examined, ~0.05).

## Checks that came back clean
* Specificity: 8 placebo categories, INVENTORIES-positive and after-close placebos: mean Sharpe -0.60..+0.54 (no category-level artefact). Time-shifted signal: 0 of 200 shifts reach the real Sharpe.
* Not drift: the market's drift was -3.8, -4.2, **+0.9** bps/day by third; the rule earns in the +0.9 era; and a signal with the same long/short balance but no information (shifted signal) earns -0.24 Sharpe.
* Cost/delay robustness (above): Sharpe stays > 1 at 3x fees; 1-bar delay costs ~0.15 Sharpe.
* Lookahead: strategy sign matches the backtest signal on all 170 replay days using only tick-delivered data (test).

## Rejection-criteria scorecard (brief section 8)
| criterion | result |
|---|---|
| fails out of sample | **pass**: positive in all blocks, holdout Sharpe 2.7-3.1 (lightly contaminated) |
| depends on a few large wins | **PARTIAL FAIL**: top 5 % of trades = 83 % of profit; best 10 days removed -> Sharpe 0.90 (still positive) |
| unstable parameters | pass: the rule has no fitted numeric parameter; lot cap / fraction change Sharpe by < 0.1 |
| fails after costs | pass (net +34.7 % over 510 days, costs 6.6 %; positive up to 4x fees) |
| fails under delays | pass (1-3 bar delays: mean Sharpe 1.65-1.91; one block 0.11 at 2 bars) |
| excessive drawdown | pass (max 8.7 % in 510 days; bootstrap 99 % of a 170-day session 13.4 %) |
| future information | pass (tests) |
| one historical regime only | pass with caveat: both low/high vol, both trending directions positive (1.0-2.5) |
| insufficient trades | pass (>= 74 per 170-day block; need 8) |

## Auditor's overall opinion
The rule is the best-supported hypothesis in this dataset, but "best supported" here means a **modest, statistically marginal edge**, with documented precedent (the Thursday/Friday rules) that equally strong-looking patterns in this synthetic market can switch off. It justifies **simulated/practice testing**, not confidence about a scored result.
