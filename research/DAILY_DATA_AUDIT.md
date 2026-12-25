# Daily data audit - 2026-12-25 (folder `muniquant_qualifier_history 7`)

## Which challenge is this?
The folder is **byte-identical to `muniquant_qualifier_history_practice_s01.zip`** (SHA-256 of prices_hourly.csv `295b5a40e0559b4a...`, same md5 as the ZIP member).
It is the **PRACTICE challenge**: the AI_BOT_GUIDE says the practice challenge "works the same way and is not scored".
It differs from the 23 Dec archive (different prices/news hashes). Nothing from other days' data was mixed in; the 23 Dec archive was only opened to compare hashes.

## Files (originals untouched)
| file | rows | content |
|---|---|---|
| prices_hourly.csv | 18,792 | 2020-12-15 08:00:00 .. 2026-12-15 19:00:00 (1566 trading days x 12 bars) |
| prices_daily.csv | 1,566 | 2020-12-15 .. 2026-12-15 |
| news.csv | 23,200 | 2020-12-15 05:51:00 .. 2026-12-15 23:46:00 |
| README.md, AI_BOT_GUIDE.md, muniquant_client.py, qualifier_bot_template.py | - | official rules, API, template (client md5 identical to the 23 Dec archive) |

## Sufficiency
1566 days of hourly history is plenty for chronological validation (the 5-fold 510/170/170 scheme fits: 5x170+... see WALK_FORWARD_RESULTS). The **live session is a different, unseen 170 day path** that "continues right after the last day of the history" (2026-12-16 onward). Historical patterns "may disappear" (guide); the recent history shows that they do.

## Information available at each decision time
At the tick that closes bar X the bot knows: closes/mid of all bars <= X, and the headlines delivered so far. Headlines are delivered with the tick just before their `tradable_from_bar`; earliest tradable time = the open of that bar (a market order sent after the tick fills at that bar's open +- 2.5 bps).
Pre-open headlines (00:00-07:59) and after-close headlines (20:00-23:59) are all tradable from the next 08:00 open, i.e. they are delivered with the 19:00 tick of the previous trading day.

## Cannot be tested reliably
* Live delivery timing of the news batch (only documented, not observable offline; the bot refuses to trade when the expected batch is missing).
* Fill-price slippage beyond the documented 2.5 bps (history has `avg_spread_usd` only; no order-book).
* Server order latency / 429 behaviour (modelled with a clip-rate stress, not measured).
* Regime persistence into the live path.
