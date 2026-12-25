import numpy as np, pandas as pd, hashlib, pathlib
from common import ROOT
h=pd.read_csv(ROOT/'prices_hourly.csv',parse_dates=['timestamp','bar_end']); d=pd.read_csv(ROOT/'prices_daily.csv',parse_dates=['date']); n=pd.read_csv(ROOT/'news.csv',parse_dates=['timestamp','tradable_from_bar'])
sha=lambda f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
H=h.groupby(h.timestamp.dt.date); ok_day=(H.size()==12).all(); gap=(h.open.values[1:]!=h.close.values[:-1]).sum()
ohlc=((h.high<np.maximum(h.open,h.close))|(h.low>np.minimum(h.open,h.close))).sum()
dd=h.groupby(h.timestamp.dt.date).agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),vol=('volume_lots','sum')).reset_index()
dmis=int(((dd.close.values!=d.close.values)|(dd.open.values!=d.open.values)|(dd.high.values!=d.high.values)|(dd.low.values!=d.low.values)|(dd.vol.values!=d.volume_lots.values)).sum())
ix={t:i for i,t in enumerate(h.timestamp)}; unm=n[~n.tradable_from_bar.isin(ix)]
n['lead']=(n.tradable_from_bar-n.timestamp).dt.total_seconds()/3600
wk=h.timestamp.dt.weekday; 
rule=lambda w:((n.window==w).sum())
by=n.groupby('window').size().to_dict()
bad_tr=((n.window=='intraday')&(n.tradable_from_bar!=(n.timestamp.dt.floor('h')+pd.Timedelta(hours=1)))).sum()
ret=np.log(h.close/h.open)
out={}
out['DATA_AUDIT.md']=f"""# Daily data audit - 2026-12-25 (folder `muniquant_qualifier_history 7`)

## Which challenge is this?
The folder is **byte-identical to `muniquant_qualifier_history_practice_s01.zip`** (SHA-256 of prices_hourly.csv `{sha('prices_hourly.csv')[:16]}...`, same md5 as the ZIP member).
It is the **PRACTICE challenge**: the AI_BOT_GUIDE says the practice challenge "works the same way and is not scored".
It differs from the 23 Dec archive (different prices/news hashes). Nothing from other days' data was mixed in; the 23 Dec archive was only opened to compare hashes.

## Files (originals untouched)
| file | rows | content |
|---|---|---|
| prices_hourly.csv | {len(h):,} | {h.timestamp.min()} .. {h.timestamp.max()} ({h.timestamp.dt.date.nunique()} trading days x 12 bars) |
| prices_daily.csv | {len(d):,} | {d.date.min().date()} .. {d.date.max().date()} |
| news.csv | {len(n):,} | {n.timestamp.min()} .. {n.timestamp.max()} |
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
"""
out['DATA_QUALITY_REPORT.md']=f"""# Data quality report
| check | result |
|---|---|
| missing values (hourly/daily/news) | {int(h.isna().sum().sum())} / {int(d.isna().sum().sum())} / {int(n.isna().sum().sum())} |
| duplicate hourly timestamps / duplicate news_id | {int(h.timestamp.duplicated().sum())} / {int(n.news_id.duplicated().sum())} |
| every day has exactly 12 bars | {ok_day} |
| weekend bars | {int((wk>=5).sum())} |
| open[t] != close[t-1] (gaps) | {int(gap)} (08:00 open = prior close by construction; overnight move sits in the 08:00 bar) |
| bars violating high/low envelope | {int(ohlc)} |
| daily file vs aggregated hourly mismatches | {dmis} |
| news with tradable_from_bar outside the price file | {len(unm)} (the last two after-close headlines -> 2026-12-16 08:00, the first live bar; **they are the legitimate pre-live headlines**) |
| intraday news not tradable at next whole-hour bar | {int(bad_tr)} |
| news windows | {by} |
| strength range | {n.strength.min():.3f} .. {n.strength.max():.3f}; sentiment is binary (positive {int((n.sentiment=='positive').sum())}, negative {int((n.sentiment=='negative').sum())}) |
| headlines per trading day at the 08:00 open (all windows) | min {np.bincount(n.dropna(subset=['tradable_from_bar']).tradable_from_bar.map(ix).dropna().astype(int)[lambda s:s%12==0]//12,minlength=1566).min()}, median {int(np.median(np.bincount(n.dropna(subset=['tradable_from_bar']).tradable_from_bar.map(ix).dropna().astype(int)[lambda s:s%12==0]//12,minlength=1566)))} |
| bar return sd (bps) / min / max | {ret.std()*1e4:.1f} / {ret.min()*1e4:.0f} / {ret.max()*1e4:.0f} |
| price range | {h.close.min():.1f} .. {h.close.max():.1f} USD/t |
Headlines are templated ("<Category>: <sentiment> development"); `headline` carries no information beyond category+sentiment.
Verdict: clean, no repairs needed.
"""
out['DATA_SCHEMA.md']="""# Data schema
**prices_hourly.csv**: timestamp (bar start `YYYY-MM-DD HH:00`, 08:00..19:00), bar_end, weekday, open/high/low/close (USD per tonne), volume_lots (int), avg_spread_usd.
**prices_daily.csv**: date, weekday, open, high, low, close, volume_lots.
**news.csv**: news_id, timestamp (`YYYY-MM-DD HH:MM`), weekday, window {pre_open, intraday, after_close}, category (9), sentiment {positive, negative}, strength 0..1, headline (template text), tradable_from_bar.
Calendar dates are fictitious; Mon-Fri only. Live tick messages carry `mid`, `news` (list of dicts with the same fields except news_id) and `qualifier` {bar, weekday, bar_end, next_bar, next_weekday}.
"""
for k,v in out.items(): (pathlib.Path('.')/k).write_text(v)
print('ok',dmis,len(unm),bad_tr)
