# Competition rules audit (verified from AI_BOT_GUIDE.md, README.md and the client source in this folder)

Sources read in full: `AI_BOT_GUIDE.md`, `README.md`, `muniquant_client.py`, `qualifier_bot_template.py`. The reference values in the brief were **checked, not assumed**.

| item | verified value | source |
|---|---|---|
| Session | 170 trading days x 12 hourly bars = **2,040 bars**, played at 0.5 s per bar (~17 min). Live data continues right after the last history day (first live bar: Wed 2026-12-16 08:00 for this archive) | guide s1, README |
| Start | "Start" begins 60 minutes of team analysis, then the session starts by itself; cannot be paused/repeated | guide s1 |
| Capital | 1,000,000 USD per challenge, **one account shared by all team members and bots** | guide s1 |
| Lot | 25 t | s3 |
| Order type / size | market orders only, <= **5 lots** per order | s3 |
| Position limit | **+/-20 lots** (account) | s3 |
| Capital limit | position value <= **100 %** of equity (long or short) | s3 |
| Cost | fill at price **+2.5 bps (buy) / -2.5 bps (sell)**; fills always complete, no slippage beyond that | s3 |
| Rate limit | **5 order actions per second per account** (team-wide); the client waits and retries on HTTP 429 | s3, client |
| End | open positions are closed at the last price when the session ends | s3 |
| Fill timing | an order sent right after the tick of bar X fills at the close of X = open of next bar | s4 |
| News timing | a headline is published with the tick **just before** its `tradable_from_bar`; reacting immediately is exactly on time. Pre-start headlines arrive in the first `snapshot` (`step == -1`) | s2, s4, template |
| Bot-key semantics | with a bot key `c.position()/set_exposure()/target_position()` act on **that bot's own lots**; account limits are still shared; `account()['bot']` holds the bot's block | s6, client |
| Scoring | Sharpe ratio of **hourly returns over the whole session** (flat hours = 0 %); best team 100 pts, lowest 1; return is only a tie-break; being invested all the time is not rewarded | s1 |
| Completed trade | position opened and closed again and held through >= 1 hourly bar; several orders building one position = one trade; long->short closes one and opens the next | s1 |
| Trade minimum | < 8 completed trades scale points down (4 trades = half); 0 trades = 0 points | s1 |
| Challenges | 14 challenges; best 11 count; each played once; last start Wed 30 Dec 22:40 | s1 |

All reference values in the brief (12 bars/session day, 25 t lot, +/-20 lots, 5-lot clip, 2.5 bps, 100 % notional, 5 actions/s team-wide) are confirmed. The "12 bars per session" in the brief is 12 bars per *day*; a session has 2,040 bars.

## This folder is the PRACTICE challenge
`prices_hourly.csv`, `news.csv`, `README.md` are byte-identical to `muniquant_qualifier_history_practice_s01.zip`. The guide states the practice challenge "works the same way and is not scored".

## What cannot be verified offline
* Real order latency and whether the server ever returns partial fills (the guide says fills are always complete; the bot handles partials anyway).
* Whether the final forced close at session end is charged 2.5 bps (the bot therefore flattens itself 3 bars early; cost ~0.05 %).
* Whether the first order can be sent before tick 0 (the bot assumes **no**: the first entry happens after tick 0, one bar late).
* That pre-open headlines really arrive in the 19:00 tick of the previous day (documented, not observable without connecting). If they arrive later the bot **holds** instead of trading (tested).

## Differences vs. previous challenge days
This archive's client file has the same md5 as the 23 Dec archive; the 23 Dec data was **not** used. Nothing in this strategy reuses the 23 Dec cycle strategy or parameters.
