"""Robustness suite for the FINAL configuration only (INVENTORIES-FLIP, 0.90 fraction, lot cap 12). Blocks: 6 x 170 days from day 546."""
import numpy as np, pandas as pd, engine, strategies as S
from engine import simulate, metrics, FEE, ANN
from robust import sim_rate
engine.MAXPOS=12; ND=S.ND; E=S.day(S.INV); bl=[(a,a+170) for a in range(546,1566,170)]; rows=[]
OL=dict(size=.9,cap=12,per_bar=2,per_window=4,window=2)
def rep(name,f,ex=None):
    m=[metrics(f(a*12,b*12)) for a,b in bl]; l=m[-3:]
    rows.append(dict(test=name,**{f'sharpe_{a}':x['sharpe'] for (a,b),x in zip(bl,m)},mean_sharpe_6=np.mean([x['sharpe'] for x in m]),min_sharpe=min(x['sharpe'] for x in m),late3_net_pct=np.mean([x['net'] for x in l]),worst_dd_pct=max(x['maxdd'] for x in m),min_trades=min(x['trades'] for x in m),cost_pct_per_block=np.mean([x['cost'] for x in m])))
rep('baseline, ideal fills',lambda a,b:simulate(E,S.PX,a,b))
rep('baseline, order-level fills (2 clips/bar, 4 per 2 bars)',lambda a,b:sim_rate(E,S.PX,a,b,**OL))
rep('very slow fills (1 clip/bar)',lambda a,b:sim_rate(E,S.PX,a,b,size=.9,cap=12,per_bar=1,per_window=2,window=2))
for d in (1,2,3): rep(f'execution delay {d} bar(s)',lambda a,b:simulate(E,S.PX,a,b,delay=d))
for k in (2,3,4): rep(f'fees x{k} ({2.5*k:g} bps/side)',lambda a,b:simulate(E,S.PX,a,b,fee=k*FEE))
rep('fees x2 + 1 bar delay',lambda a,b:simulate(E,S.PX,a,b,fee=2*FEE,delay=1))
x=S.INV
rep('long only (flat when absent)',lambda a,b:simulate(S.day(np.maximum(x,0)),S.PX,a,b)); rep('short only (flat when present)',lambda a,b:simulate(S.day(np.minimum(x,0)),S.PX,a,b))
for cap in (4,8,12,16,20):
    engine.MAXPOS=cap; rep(f'lot cap {cap}',lambda a,b:simulate(E,S.PX,a,b)); engine.MAXPOS=12
rep('half exposure (6 lots)',lambda a,b:simulate(E*.5,S.PX,a,b))
rep('signal strength: only strength>=0.3 headlines count',lambda a,b:simulate(S.day(np.where(np.isin(np.arange(ND),S.g[(S.g.window=='pre_open')&(S.g.category=='INVENTORIES')&(S.g.sg==-1)&(S.g.strength>=.3)].d.unique()),1.,-1.)),S.PX,a,b))
for c in S.CATS:
    if c!='INVENTORIES': rep(f'placebo: {c} negative pre-open',lambda a,b:simulate(S.day(S.pres('pre_open',c,-1)),S.PX,a,b))
rep('placebo: INVENTORIES POSITIVE pre-open',lambda a,b:simulate(S.day(S.pres('pre_open','INVENTORIES',1)),S.PX,a,b))
rep('placebo: INVENTORIES negative AFTER-CLOSE window',lambda a,b:simulate(S.day(S.pres('after_close','INVENTORIES',-1)),S.PX,a,b))
rep('negated rule (sign flipped)',lambda a,b:simulate(-E,S.PX,a,b))
rng=np.random.default_rng(11)
for q in (.1,.2,.3):
    ys=[S.day(np.where(rng.random(ND)<q,-x,x)) for _ in range(30)]; ms=np.array([[metrics(simulate(y,S.PX,a*12,b*12))['sharpe'] for a,b in bl] for y in ys]).mean(0)
    rows.append(dict(test=f'{q:.0%} of daily signals randomly flipped (mean of 30)',**{f'sharpe_{a}':v for (a,b),v in zip(bl,ms)},mean_sharpe_6=ms.mean(),min_sharpe=ms.min()))
# time-shifted news placebo: use the news of a random other day
sh=[]
for _ in range(200):
    perm=np.roll(x,rng.integers(5,ND-5)); sh.append([metrics(simulate(S.day(perm),S.PX,a*12,b*12))['sharpe'] for a,b in bl])
sh=np.array(sh); rows.append(dict(test='placebo: signal circularly time-shifted (mean of 200)',**{f'sharpe_{a}':v for (a,b),v in zip(bl,sh.mean(0))},mean_sharpe_6=sh.mean(),min_sharpe=sh.mean(0).min()))
print('permutation: P(mean-6-block Sharpe of shifted signal >= actual) =',(sh.mean(1)>=np.mean([metrics(simulate(E,S.PX,a*12,b*12))['sharpe'] for a,b in bl])).mean())
D=pd.DataFrame(rows); D.round(3).to_csv('../results/ROBUSTNESS_FINAL.csv',index=False); pd.set_option('display.width',250); print(D.drop(columns=['cost_pct_per_block']).round(2).to_string())
# regimes + concentration on last 510 days
a,b=1056,1566; res=sim_rate(E,S.PX,a*12,b*12,**OL); d=res['r'].reshape(-1,12); dd=np.log1p(d).sum(1)
v=pd.Series(S.R).rolling(20).std().shift(1).values[a:b]; md=np.median(v)
print('vol regime Sharpe low/high',[round(dd[k].mean()/dd[k].std()*252**.5,2) for k in (v<=md,v>md)])
tr=(S.PX[1:]/S.PX[:-1]-1); trend=pd.Series(np.log(S.PX[::12][:ND])).diff(60).values[a:b]
print('trend regime Sharpe down/up (60d)',[round(dd[k].mean()/dd[k].std()*252**.5,2) for k in (trend<0,trend>=0)])
yr=S.h.timestamp.dt.year.values[::12][a:b]; print('by calendar year Sharpe',{int(y):round(dd[yr==y].mean()/dd[yr==y].std()*252**.5,2) for y in np.unique(yr)})
wdk=S.WD[a:b]; print('by weekday mean pnl bps',{k:round(float(dd[wdk==i].mean()*1e4),1) for i,k in enumerate(['Mon','Tue','Wed','Thu','Fri'])})
pnl=np.array([t[3] for t in res['trades']]); s=np.sort(pnl)[::-1]; print('profit w/o top 5% trades',round(pnl.sum()-s[:int(len(s)*.05)].sum()),'of',round(pnl.sum()),'; share of top 5%',round(s[:int(len(s)*.05)].sum()/pnl.sum(),2),'; trades',len(pnl))
bd=[(S.h.timestamp[a*12].date(),0)]; 
for k in (1,5,10): print('Sharpe w/o best',k,'days',round((x:=np.sort(dd)[:-k]).mean()/x.std()*252**.5,2))
cs=np.cumsum(np.log1p(d).sum(1)); print('best 170d block share of total log-return', round((max(cs[i+170]-cs[i] for i in range(len(cs)-170))/cs[-1]),2))
