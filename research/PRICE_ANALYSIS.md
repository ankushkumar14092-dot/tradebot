# Price analysis (charts 1-7; code: `scan1.py`, `scan2.py`, `desc.py`, `decay.py`, `rev.py`, `cyc.py`)

## Distribution and dynamics
* 18,792 hourly bars. Hourly sd **39.0 bps** (08:00 bar, which carries the overnight move, 50 bps; other bars 37.8). Excess kurtosis 1.85, skew 0.0. Daily sd **152 bps**, kurtosis 1.0. Largest daily move 684 bps. Price 1,452-2,760 USD/t, falling from 2,500 to 1,736 (log -0.365, i.e. -0.19 bps/hour).
* **Drift** by third of the history: -3.8, -4.2, **+0.9** bps/day; buy-and-hold is not an edge. The last third is no longer falling, so a rule that profits from short exposure cannot be explained by drift (checked again in ROBUSTNESS_REPORT).
* **Autocorrelation**: hourly lag-1 0.024; daily lag-1 -0.04; Ljung-Box (10 daily lags) p = 0.82: no linear predictability in daily returns. Hourly positive autocorrelation existed in days 0-600 (variance ratio day/hour 1.5, 1.6, 1.5 in the first 600 days) and **faded** (1.27, 1.35, 1.08, 0.96 in the following 200-day blocks).
* **Volatility clustering** is present: autocorrelation of |daily return| 0.10-0.16 at lags 1-5. Vol regime (20-day sd) ranges 120-280 bps/day.
* **Intraday/seasonal**: mean bar return by hour has |t| <= 1.8 (largest: bar 7, the 15:00 bar, -1.96 bps). Weekday x hour cells (60 cells) peak at -5.5/+4.1 bps, as expected from chance (chart 7). Weekday means of the daily return: |t| <= 1.5.
* **Cycles**: periodogram of daily returns per 100-day block never exceeds the noise maximum (~5.9) by more than 0.1 and the peak period jumps between 2 and 48 days. A 2-day alternation (lag-1 acf -0.21 to -0.28) existed in days 1000-1100 only (that is the kind of effect a previous day's bot used; it is not persistent here: `PRICE gated alternation` fails, Sharpe -1.06).
* **Momentum/mean reversion**: 119 look-back signs tested (2-120 days): best is a 69-day *reversal*, t = -2.4 on the search window (-3.8 with the holdout included); Bonferroni needs |t| > 4.6 -> rejected.
* **Intraday continuation** (sign of open->hour k predicts the rest of the day): significant on the full pre-1396 data (t = 4.2-5.5, strongest on Thursdays) but it **decayed to ~0 after day ~1000** (hourly acf 0.04-0.07 -> 0 -> -0.01). Walk-forward Sharpe of the tradable version: -1.43, 1.82, 0.01, 0.76, -1.69 -> rejected.
* **Volume/range/spread**: daily volume, range, spread, close-location and last-hour volume imbalance as predictors of the next day: |t| <= 3.0 and sign-unstable (best: high-volume days reverse in the last 400 days, t = -2.6 for the top quintile, but the same filter was +/- in earlier eras) -> `PRICE high-volume reversal` fails fold 5 (-0.69).
* **Extreme moves/gaps**: after an hourly move > 2 sd the next 12 bars *continued* in days < 1000 (+20 bps, t = 3.3) and *reverse* in days >= 1000 (-22 bps, t = -2.4): the sign flip is the regime change itself.

## Regime evidence
Price-pattern effects visible in the first 1,000 days (intraday continuation, 2-day alternation, volume-continuation) **do not survive into the last 500 days**. This is the main reason price-only strategies are rejected, and a warning that any pattern can switch off in the live path.

## Multiple-testing context
scan2 (recent window, 12,828 conditional tests: calendar, price, lagged-price, momentum, bar-to-bar, news-count, event-horizon) produced 5 results with |t| > 3.5 versus **6.0 expected by chance**. Nothing in price alone beats noise.
