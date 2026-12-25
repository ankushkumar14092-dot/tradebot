# News analysis (charts 8-14, 21; code: `scan1.py`, `scan2.py`, `presence.py`, `inv.py`, `dose.py`, `charts.py`)

## Content
23,200 headlines: positive 56.7 %, negative 43.3 %. Windows: pre-open 7,456 (4.8/day), intraday 9,217 (5.9/day), after-close 6,525 (4.2/day). Three categories (SUPPLY_DISRUPTION 6,068, ENERGY_COSTS 6,054, INVENTORIES 4,843) are 73 % of all headlines; six categories have ~1,000 each. Headline text is a template ("Category: sentiment development"); **only category, sentiment, strength and timing carry information**. Every trading day has >= 1 pre-open headline and a median 9 headlines tradable at the 08:00 open. News flow is stationary (~320/month).

## Event studies (all headlines, sentiment-signed, **drift-adjusted**, h = 1..48 bars after the tradable bar)
Pooled t-statistics 0.5, 0.0, -0.2, 0.3, 0.4, -0.2 at 1/3/6/12/24/48 h. **Sentiment alone has no measurable price effect.** By category x horizon (54 cells, chart 14) the largest |t| is 1.9 and overlapping events overstate even that. Strength quintiles give no monotone pattern (12 h signed mean: -1.9, +2.5, +2.8, 0.0, -2.2 bps). Multi-headline days and conflicting headlines: no sign agreement helps (naive net-sentiment trading, 20 configs, walk-forward mean Sharpe -0.84). Before drift adjustment, long-horizon cells look "significant" (e.g. SUPPLY_DISRUPTION at 120 h, t = -3.0) - this is the -0.19 bps/hour drift multiplied by an unbalanced positive/negative mix, **not** a news effect.

## Daily presence/absence contrast (the productive view)
Looking at *which* headlines exist in the pre-open window (known at 08:00) rather than at their sentiment sign gives three rules on the first 1,396 days (family of 184 weekday x window x category x sentiment presence rules):

| rule (open-to-close return of the day) | present vs absent, search data | what happened later |
|---|---|---|
| Friday, pre-open ENERGY_COSTS **positive** | +66 vs -152 bps, contrast t = 10.1-10.7 | contrast +97/-213 in days <900, **+13/-27 in days 900-1396**; mean PnL per Friday in the 50-day blocks after day 1050: -9, -80, -38, +68, -62, +38, -9 bps, i.e. ~0 -> **decayed** |
| Thursday, after-close SUPPLY_DISRUPTION **positive** | -66 vs +198 bps, t = -9.0 | contrast -88/+250 then -30/+53; ~0 after day ~1050 -> **decayed** |
| Any day, pre-open INVENTORIES **negative** | +10.3 vs -26.8 bps, **t = 4.35** (883 vs 513 days) | positive in **all 9** 170-day blocks (t = 2.3, 1.2, 0.7, 1.2, 2.7, 1.5, 1.2, 1.9, **2.4 in the last 170 days**) -> **persistent** |

Family-wise permutation test for the INVENTORIES rule (max |t| over the 184-rule family under shuffled labels within weekday, 1,000 permutations): **p = 0.045**, i.e. only just significant after correcting for having searched 184 rules; 95 % critical |t| = 4.28.
Specificity: positive INVENTORIES, INVENTORIES in the after-close window and the 8 other categories' negative pre-open news (same construction) have mean Sharpe -0.60 .. +0.54 (ROBUSTNESS_REPORT). A circular time-shift of the signal gives mean Sharpe -0.24 (0/200 shifts reach the true rule).
Dose-response: the effect is on presence, not strength (strength >= 0.2/0.3/0.4/0.5/0.6 thresholds shrink it); days with two pre-open INVENTORIES-negative headlines are too rare (n < 25) to show an extra effect beyond presence. After-close INVENTORIES news is unstable (|t| <= 2.4, sign changes by era) and is not used.
Leg structure (chart 21): "absent" days average -2 to -50 bps in every block (short leg is the stronger, more stable leg); "present" days average +6 to +24 bps in 7/9 blocks and slightly negative in 2.

## Economic rationale
None is knowable: the market is synthetic. The pattern is consistent with a hidden inventory-state variable that generates both the headlines and a slow price drift. That is a hypothesis, not evidence; the claim rests on statistics only, so it can disappear exactly like the Thursday/Friday rules did.

## What cannot be tested
Immediate (<1 bar) reactions, intrabar fills, and anything that depends on the live news delivery latency.
