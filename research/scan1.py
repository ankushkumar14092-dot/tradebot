"""Exploratory conditional scan on days 0..1395 only (holdout sealed). Reports |t| leaders and the count tested."""
import itertools, numpy as np, pandas as pd
from common import load, HOLD
h, n, C = load(); ND = len(h)//12; T = ND-HOLD
wd = h.weekday.values[::12]; dates = h.timestamp[::12].reset_index(drop=True)
O = C[np.arange(ND)*12]; L = C[np.arange(ND)*12+12]
R = (L-O)*1e4; P = (np.diff(C)*1e4).reshape(ND,12)
rows=[]
def rec(name, ret, mask):
    m = mask.copy(); m[T:] = False; x = ret[m]; x=x[~np.isnan(x)]
    if len(x) < 25: return
    idx=np.flatnonzero(m); bl=[np.nanmean(ret[idx[(idx>=a)&(idx<a+T//6)]]) if ((idx>=a)&(idx<a+T//6)).any() else 0 for a in range(0,T-5,T//6)]
    s=np.sign(x.mean()); rows.append((name,len(x),x.mean(),x.mean()/x.std()*len(x)**.5,sum(np.sign(bl)==s),*np.round(bl,0)))
R1=np.r_[R[1:],np.nan]
seg={'day':R,'next':R1,'h0':P[:,0],'08-12':P[:,:4].sum(1),'12-16':P[:,4:8].sum(1),'16-20':P[:,8:].sum(1),'ex08':P[:,1:].sum(1)}
allm=np.ones(ND,bool); W={'any':allm,**{w:wd==w for w in ['Mon','Tue','Wed','Thu','Fri']}}
# calendar
dom=dates.dt.day.values; mon=dates.dt.month.values; wk=dates.dt.isocalendar().week.values.astype(int)
ym=dates.dt.year.values*12+mon; pos=pd.Series(1,range(ND)).groupby(ym).cumsum().values; rev=pd.Series(1,range(ND))[::-1].groupby(ym[::-1]).cumsum()[::-1].values
for w,m in W.items():
    for sname,sr in seg.items(): rec(f'cal|{w}|{sname}',sr,m)
for k in range(1,8):
    rec(f'cal|tdom{k}|day',R,pos==k); rec(f'cal|tdom-{k}|day',R,rev==k)
for k in range(1,13): rec(f'cal|month{k}|day',R,mon==k)
for k in range(1,6):
    for w,m in W.items(): rec(f'cal|wom{k}|{w}|day',R,m&((dom-1)//7+1==k))
for p in (0,1):
    for w,m in W.items(): rec(f'cal|wkpar{p}|{w}|day',R,m&(wk%2==p))
for a in range(12):
    for b in range(a+1,13):
        for w,m in W.items(): rec(f'intra|{a}-{b}|{w}',P[:,a:b].sum(1),m)
# price conditions, signs
prev=np.r_[np.nan,R[:-1]]
for lag in range(1,31):
    x=np.r_[[0]*lag,np.sign(R[:-lag])]
    for w,m in W.items(): rec(f'px|lag{lag}|{w}',x*R,m)
for k in (2,3,5,10,20,40,60,120):
    x=np.r_[[0]*k,np.sign(O[k:]-O[:-k])]
    for w,m in W.items(): rec(f'px|mom{k}d|{w}',x*R,m)
    x2=np.r_[[0]*(5),x[:-5]]
for a in range(1,12):
    for w,m in W.items():
        rec(f'px|open->{a} predicts rest|{w}',np.sign(P[:,:a].sum(1))*P[:,a:].sum(1),m)
    rec(f'px|bar{a-1}->bar{a}',np.sign(P[:,a-1])*P[:,a],allm)
    rec(f'px|prevday->{a} rest',np.sign(np.nan_to_num(prev))*P[:,a:].sum(1),allm)
# news presence per day (known at the open)
g=n[n.b==0]
for win in ('pre_open','after_close','both'):
  for cat in sorted(n.category.unique()):
    for sen in (1,-1):
      q=g[(g.category==cat)&(g.sg==sen)&((g.window==win)|(win=='both'))]
      m0=np.zeros(ND,bool); m0[q.d.unique()]=True
      for w,m in W.items():
        for sname in ('day','next','08-12','ex08'): rec(f'news|{win}|{cat}|{sen:+d}|{w}|{sname}',seg[sname],m&m0)
        if win!='both': rec(f'absent|{win}|{cat}|{sen:+d}|{w}|day',R,m&~m0)
# intraday headline to close and n bars
q=n[n.window=='intraday']
for cat in sorted(n.category.unique()):
  for sen in (1,-1):
    for w in W:
      e=q[(q.category==cat)&(q.sg==sen)&(w=='any' or True)]
      e=e[(w=='any')|(e.weekday==w)].drop_duplicates('i')
      for name,j in (('3h',e.i.values+3),('close',e.d.values*12+12),('nextclose',np.minimum(e.d.values*12+24,len(C)-1))):
        r=(C[np.minimum(j,len(C)-1)]-C[e.i.values])*1e4; full=pd.Series(r).groupby(e.d.values).mean()
        a=np.full(ND,np.nan); a[full.index]=full.values; rec(f'intranews|{cat}|{sen:+d}|{w}|{name}',a,~np.isnan(a))
D=pd.DataFrame(rows,columns=['name','n','mean_bps','t','same','b1','b2','b3','b4','b5','b6','b7'][:5+6]).sort_values('t',key=abs,ascending=False)
D.to_csv(str(__import__('pathlib').Path(__file__).parents[1]/'results/scan1_all.csv'),index=False)
print(len(D),'tests; |t|>3:',(D.t.abs()>3).sum(),'expected',round(len(D)*.0027,1),'| >4:',(D.t.abs()>4).sum())
print(D.head(45).round(2).to_string())
