import numpy as np, pandas as pd, strategies as S
from engine import simulate, metrics
from robust import sim_rate
ND=S.ND; bl=[(a,a+170) for a in range(546,1566,170)]
def row(name,E,f=lambda E,a,b:simulate(E,S.PX,a,b)):
    m=[metrics(f(E,a*12,b*12)) for a,b in bl]; l=m[-3:]
    print(f'{name:44s}',[round(x['sharpe'],2) for x in m],'late3 sh %.2f net %.1f dd %.1f cost %.1f trades %s'%(np.mean([x['sharpe'] for x in l]),np.mean([x['net'] for x in l]),max(x['maxdd'] for x in l),np.mean([x['cost'] for x in l]),[x['trades'] for x in l]))
for wl in (0,.5,1): row(f'inv long-weight {wl}',S.day(np.where(S.INV>0,wl,-1.)))
for wl in (0,.5,1): row(f'inv short-weight {wl} (long 1)',S.day(np.where(S.INV>0,1.,-wl)))
for L,t in ((60,-1),(120,-.5),(120,0),(200,0),(250,0.5)): row(f'inv gated L{L} thr{t}',S.day(S.gate(S.INV,L,t)))
row('inv x vol target 100',S.day(S.voltgt(S.INV,100))); row('inv x vol target 130',S.day(S.voltgt(S.INV,130)))
row('inv, trade only Mon-Wed',S.day(np.where(S.WD<3,S.INV,0)))
row('inv with 2-bar hold-out (Tue-Fri flat)',S.day(np.where(S.WD==0,S.INV,0)))
# is the news the day-d pre_open? check the weekend mapping and which window labels map to Monday 08:00
m=S.n[(S.n.b==0)&(S.WD[S.n.d]==0)]; print(m.groupby(['window']).size().to_dict(), m.weekday.value_counts().to_dict())
x=S.n[(S.n.b==0)]; print('per-day headline counts at open: min/median/max',np.bincount(x.d,minlength=ND).min(),np.median(np.bincount(x.d,minlength=ND)),np.bincount(x.d,minlength=ND).max())
