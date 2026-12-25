# Data quality report
| check | result |
|---|---|
| missing values (hourly/daily/news) | 0 / 0 / 0 |
| duplicate hourly timestamps / duplicate news_id | 0 / 0 |
| every day has exactly 12 bars | True |
| weekend bars | 0 |
| open[t] != close[t-1] (gaps) | 0 (08:00 open = prior close by construction; overnight move sits in the 08:00 bar) |
| bars violating high/low envelope | 0 |
| daily file vs aggregated hourly mismatches | 0 |
| news with tradable_from_bar outside the price file | 2 (the last two after-close headlines -> 2026-12-16 08:00, the first live bar; **they are the legitimate pre-live headlines**) |
| intraday news not tradable at next whole-hour bar | 0 |
| news windows | {'after_close': 6527, 'intraday': 9217, 'pre_open': 7456} |
| strength range | 0.004 .. 0.994; sentiment is binary (positive 13156, negative 10044) |
| headlines per trading day at the 08:00 open (all windows) | min 3, median 9 |
| bar return sd (bps) / min / max | 39.0 / -248 / 356 |
| price range | 1452.0 .. 2759.5 USD/t |
Headlines are templated ("<Category>: <sentiment> development"); `headline` carries no information beyond category+sentiment.
Verdict: clean, no repairs needed.
