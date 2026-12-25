# Data schema
**prices_hourly.csv**: timestamp (bar start `YYYY-MM-DD HH:00`, 08:00..19:00), bar_end, weekday, open/high/low/close (USD per tonne), volume_lots (int), avg_spread_usd.
**prices_daily.csv**: date, weekday, open, high, low, close, volume_lots.
**news.csv**: news_id, timestamp (`YYYY-MM-DD HH:MM`), weekday, window {pre_open, intraday, after_close}, category (9), sentiment {positive, negative}, strength 0..1, headline (template text), tradable_from_bar.
Calendar dates are fictitious; Mon-Fri only. Live tick messages carry `mid`, `news` (list of dicts with the same fields except news_id) and `qualifier` {bar, weekday, bar_end, next_bar, next_weekday}.
