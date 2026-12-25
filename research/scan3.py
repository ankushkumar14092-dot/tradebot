"""Recent-regime scan. Search window: days 1050..1395 (346 days). Holdout (1396..1565) stays sealed."""
import numpy as np, pandas as pd, sys
from common import load, HOLD
h,n,C=load(); ND=len(h)//12; T=ND; A=int(sys.argv[1]) if len(sys.argv)>1 else 1050
wd=h.weekday.values[::12]; O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4; P=(np.diff(C)*1e4).reshape(ND,12)
rows=[]
def rec(name,x,days):
    """x: pnl per day array (nan=no trade)"""
    v=x[A:T]; ok=~np.isnan(v); v1=v[ok]
    if len(v1)<20 or v1.std()==0: return
    k=np.flatnonzero(ok); hb=len(v)//4; s=np.sign(v1.mean())
    bl=[v[a:a+hb][~np.isnan(v[a:a+hb])].mean() if (~np.isnan(v[a:a+hb])).any() else 0 for a in range(0,4*hb,hb)]
    old=x[:A]; old=old[~np.isnan(old)]
    rows.append((name,len(v1),v1.mean(),v1.mean()/v1.std()*len(v1)**.5,old.mean()/old.std()*len(old)**.5 if len(old)>9 and old.std()>0 else 0,*np.round(bl,0)))
nan=np.full(ND,np.nan)
def lagsig(sig,k): return np.r_[[np.nan]*k,sig[:-k]] if k else sig
W={'any':np.ones(ND,bool),**{w:wd==w for w in ['Mon','Tue','Wed','Thu','Fri']}}
wh=lambda m,x: np.where(m,x,np.nan)
segs={(a,b):P[:,a:b].sum(1) for a in range(12) for b in range(a+1,13) if (b-a) in (1,2,3,4,6,8,11,12)}
for (a,b),x in segs.items():
    for w,m in W.items(): rec(f'cal {w} {a}-{b}',wh(m,x),None)
# earlier segment -> later segment, same day and lags 1..3 days
tg={k:segs[k] for k in [(0,12),(0,1),(1,12),(0,4),(4,8),(8,12),(0,6),(6,12)]}
for (a,b),x in segs.items():
    for (c,d),y in tg.items():
        for lag in range(0,6):
            if lag==0 and b>c: continue
            rec(f'px s{a}-{b} lag{lag} -> {c}-{d}',np.sign(lagsig(x,lag))*y,None)
for lag in range(1,61):
    for w,m in W.items(): rec(f'daylag {lag} {w}',wh(m,np.sign(lagsig(R,lag))*R),None)
for k in range(2,121):
    s=np.sign(np.r_[[np.nan]*k,O[k:]-O[:-k]]); rec(f'mom {k}d',s*R,None)
for hb in range(1,12):      # single bar -> next bar continuation by hour, and big-move conditioned
    s=P[:,hb-1]; rec(f'bar {hb-1}->{hb}',np.sign(s)*P[:,hb],None)
g=n
for win in ('pre_open','after_close','intraday','open','any'):
  gw=g if win=='any' else g[g.b==0] if win=='open' else g[g.window==win]
  for cat in list(g.category.unique())+['ALL']:
    gc=gw if cat=='ALL' else gw[gw.category==cat]
    net=np.bincount(gc.d,gc.sg,ND); cnt=np.bincount(gc.d,minlength=ND).astype(float); st=np.bincount(gc.d,gc.sg*gc.strength,ND)
    for lag in range(0 if win in('pre_open','after_close','open') else 1,6):
      for w,m in W.items():
        for nm,v in (('net',net),('st',st)):
          s=np.sign(lagsig(v,lag)); s[s==0]=np.nan; rec(f'news {win} {cat} {nm} lag{lag} {w}',wh(m,s*R),None)
        z=lagsig(cnt,lag); med=np.nanmedian(z[A:T]); rec(f'news {win} {cat} count lag{lag} {w}',wh(m,np.where(z>med,1,-1.)*R),None)
        for sen in (1,-1):
          p=np.bincount(gc.d[gc.sg==sen],minlength=ND)>0; z=lagsig(p.astype(float),lag)
          rec(f'news {win} {cat} pres{sen:+d} lag{lag} {w}',wh(m,np.where(z>0,1,-1.)*R),None)
# headline -> following k bars, by category/sentiment/weekday/hour, strong/weak
for cat in list(g.category.unique())+['ALL']:
  for sen in (1,-1):
    for lo,hi,ls in ((0,1,'all'),(.6,1,'strong'),(0,.4,'weak')):
      e0=g[((g.category==cat)|(cat=='ALL'))&(g.sg==sen)&g.strength.between(lo,hi)]
      for w in W:
        e=e0[(e0.weekday==w)|(w=='any')]
        for k in (1,2,3,4,6,8,12,24,36):
          for wn in ('intraday','offhours'):
            q=e[(e.window=='intraday')==(wn=='intraday')].drop_duplicates('i'); q=q[q.i+k<len(C)]
            if len(q)<20: continue
            a=nan.copy(); s=pd.Series((C[q.i.values+k]-C[q.i.values])*1e4).groupby(q.d.values).mean(); a[s.index]=s.values
            rec(f'evt {cat} {sen:+d} {ls} {w} {wn} {k}b',a,None)
D=pd.DataFrame(rows,columns='name n mean t t_old q1 q2 q3 q4'.split()).sort_values('t',key=abs,ascending=False)
D.to_csv(f'../results/scan2_full_from{A}.csv',index=False)
N=len(D); from scipy.stats import norm
print(N,'tests. |t|>3.5:',(D.t.abs()>3.5).sum(),'expect',round(N*2*norm.sf(3.5),1),'| Bonferroni 5% needs |t|>',round(norm.isf(.025/N),2))
for p in ('cal','px','daylag','mom','bar','news','evt'): 
    q=D[D.name.str.startswith(p+' ')]; print(len(q)); print(q.head(9).round(2).to_string(header=False))
