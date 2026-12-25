# Strategy hypotheses (all 26 families evaluated; 172 parameter configurations; 5 chronological folds each = 860 evaluations, `results/EXPERIMENT_LOG.csv`)

For every family: hypothesis -> rationale -> entry/exit -> sizing -> failure condition -> test that could reject it. Daily families hold open-to-open (target set at the 08:00 open, unchanged targets cost nothing).

| # | family (configs) | hypothesis / rationale | rejected by |
|---|---|---|---|
| A1 | NEWS naive sentiment (20) | headlines move price in their direction for 3 or 12 h, per category or pooled | fails fold 1-5 (mean Sharpe -0.84); costs of ~100 trades/fold |
| A2 | NEWS Fri/Thu fixed rules (1 each, + combined) | weekday-specific presence rules found in the scan | decay after day ~1050 (fold 3-5 <= 0) |
| A3 | NEWS adaptive selector (16) | each weekday follow the currently best of 36 presence rules (trailing t) | too few trades (17-60/fold), weak late folds |
| A4 | NEWS Mon / Mon-Wed / all-days inventories (5+) | inventories presence flips direction daily | **survives** (all-days variant) |
| A5 | NEWS inventories gated (9) | switch off when trailing evidence turns negative | never improves; dominated |
| B1-B7 | PRICE momentum (7), reversal (7), breakout (4), intraday trend (8), high-volume reversal (4), gated alternation (9), vol-target momentum (6) | classic patterns | all rejected: negative mean Sharpe or sign instability |
| C1-C6 | HYBRID gated Thu/Fri + Mon (15), + vol target (18), + alternation (9), + intraday (4), news-agrees-with-momentum (3), inventories + gated Thu/Fri (12) and + vol target (8), inventories agrees with trend (3) | confirm or combine | see WALK_FORWARD_RESULTS; the Thu/Fri overlay is inactive since day ~1050; vol targeting and trend filters add nothing |
| D | Risk variants: fixed exposure, lot caps 4-20, vol targeting at 80-130 bps, half exposure, gating | sizing doesn't change Sharpe materially (ROBUSTNESS_REPORT) | kept simple: fixed fraction, lot cap 12 |

Not built: machine learning (no simple baseline beyond noise except one presence feature; a model would be fit on ~1,400 daily rows with high-dimensional news features and would add overfitting risk without a demonstrated need). Documented here as a decision.

## Selected hypothesis, precisely (INVENTORIES-FLIP)
* **Entry**: at each trading day's 08:00 open (order sent after the previous day's 19:00 tick): LONG if at least one *negative-sentiment INVENTORIES* headline was published in the pre-open window; else SHORT (given a non-empty pre-open batch).
* **Exit**: none intra-day; the position is reversed/maintained at the next day's open. Flat for the last 3 bars.
* **Size**: `floor(0.90 x equity / (25 x price x (1 +/- 2.5 bps)))`, capped at 12 lots (~52 % of equity at 1,736 USD/t).
* **Expected failure**: the presence/absence relation disappears (as the Thu/Fri ones did); the live news batch arrives late; high-volatility periods (Sharpe 1.0 in high vs 2.4 in low vol).
* **Falsification tests**: placebo categories, time-shifted signal, flipped signal, delay/fee stress, per-block sign test, holdout - all in ROBUSTNESS_REPORT.
