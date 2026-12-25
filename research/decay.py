"""Time path of the two leading rules plus a scan restricted to the recent search period (days 700..1395)."""
import numpy as np, pandas as pd
from common import load, HOLD
h,n,C=load(); ND=len(h)//12; T=ND-HOLD
wd=h.weekday.values[::12]; O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4
g=n[n.b==0]
def pres(win,cat,sen):
    m=np.zeros(ND,bool); m[g[(g.window==win)&(g.category==cat)&(g.sg==sen)].d.unique()]=True; return m
rules={'Fri':(wd=='Fri',pres('pre_open','ENERGY_COSTS',1),1),'Thu':(wd=='Thu',pres('after_close','SUPPLY_DISRUPTION',1),-1)}
for k,(w,p,s) in rules.items():
    pnl=np.where(p,1,-1)*s*R
    print(k,'pnl per ~50 days (mean bps, n):')
    print([ (a,round(pnl[a:a+50][w[a:a+50]].mean())) for a in range(0,T,50)])
    for a,b in ((0,900),(900,T)): print(a,b,'present',R[a:b][(w&p)[a:b]].mean().round(1),'absent',R[a:b][(w&~p)[a:b]].mean().round(1))
print('vol by 50d (bps/day)',[round(R[a:a+50].std()) for a in range(0,T,50)])
# generic: difference present-minus-absent for all weekday x window x cat x sentiment by thirds, + centred sign score
rows=[]
for a0,b0 in ((0,T),(700,T),(1000,T)):
  idx=np.zeros(ND,bool); idx[a0:b0]=True
  for w in ['any','Mon','Tue','Wed','Thu','Fri']:
    wm=(wd==w)|(w=='any')
    for win in ('pre_open','after_close'):
      for cat in g.category.unique():
        for sen in (1,-1):
          p=pres(win,cat,sen); x=R[idx&wm&p]; y=R[idx&wm&~p]
          if min(len(x),len(y))<12: continue
          rows.append((a0,w,win,cat,sen,len(x),len(y),x.mean(),y.mean(),(x.mean()-y.mean())/np.sqrt(x.var()/len(x)+y.var()/len(y))))
D=pd.DataFrame(rows,columns='from day win cat sen n_p n_a mean_p mean_a t'.split())
for a0 in (0,700,1000): 
    q=D[D['from']==a0]; print(len(q)); print(q.sort_values('t',key=abs,ascending=False).head(9).round(1).to_string())
# daily ac by blocks, lag 1..10
print('daily ac by 200d blocks')
for a in range(0,T-100,200):
    x=R[a:min(a+200,T)]; print(a,[round(np.corrcoef(x[:-k],x[k:])[0,1],2) for k in range(1,16)])
P=(np.diff(C)*1e4).reshape(ND,12)
print('hourly ac by 200d'); 
for a in range(0,T-100,200):
    x=P[a:min(a+200,T)].ravel(); print(a,[round(np.corrcoef(x[:-k],x[k:])[0,1],3) for k in range(1,13)], 'VR day/hour',round(R[a:a+200].var()/(P[a:a+200]**2).sum(1).mean(),2))
