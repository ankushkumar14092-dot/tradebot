"""Form of the inventories effect. Development window: days 546..1395; days 1396..1565 shown separately (already opened)."""
import numpy as np, pandas as pd, strategies as S
R,wd,ND=S.R,S.WD,S.ND; idx=np.arange(ND); q=S.g[S.g.category=='INVENTORIES']
def cnt(win,sen,st=False):
    e=q[(q.window==win)&(q.sg==sen)]; return np.bincount(e.d,e.strength if st else None,ND).astype(float)
f={(w,s):cnt(w,s) for w in('pre_open','after_close') for s in(1,-1)}
t=lambda x:(round(float(x.mean()),1),round(float(x.mean()/x.std()*len(x)**.5),2),len(x)) if len(x)>4 else None
for nm,m in (('Mon',wd==0),('Tue-Fri',wd>0),('Tue+Wed',(wd==1)|(wd==2)),('all',wd>=0)):
    for a,b in ((36,546),(546,1396),(1396,1566)):
        k=m&(idx>=a)&(idx<b); X=np.c_[np.ones(k.sum()),f['pre_open',-1][k],f['pre_open',1][k],f['after_close',-1][k],f['after_close',1][k]]
        be,_,_,_=np.linalg.lstsq(X,R[k],rcond=None); e=R[k]-X@be; se=np.sqrt(np.diag(np.linalg.pinv(X.T@X))*e.var()*len(e)/(len(e)-5)); print(nm,a,b,'t(preNeg,prePos,acNeg,acPos)=',(be/se)[1:].round(2),'beta',be[1:].round(0),end=' ')
        print('by preNeg count',[t(R[k&(f['pre_open',-1]==c)]) for c in (0,1,2,3)])
tot=sum(f.values())
print('total count all days by bucket', [(a,[t(R[(idx>=a)&(idx<b)&(tot>=lo)&(tot<=hi)]) for lo,hi in((0,0),(1,1),(2,2),(3,3),(4,9))]) for a,b in((36,546),(546,1396),(1396,1566))])
# presence variants on Monday: strength threshold
for thr in (0,.2,.3,.4,.5,.6):
    p=np.zeros(ND,bool); p[q[(q.window=='pre_open')&(q.sg==-1)&(q.strength>=thr)].d.unique()]=True
    print('Mon strength>=',thr,[t(np.where(p,1,-1)[k]*R[k]) for a,b in((36,546),(546,1396),(1396,1566)) for k in [(wd==0)&(idx>=a)&(idx<b)]])
m=(wd==0); pn=S.MON*S.P.T; print('Mon hourly pnl from 546',pn.T[m&(idx>=546)].mean(0).round(1)); 
for L in (1,2,3,4): x=S.MON[:-L]*R[L:]; k=(wd[:-L]==0)&(idx[:-L]>=546); print('spill +%dd'%L,t(x[k]))
# extended rule table on recents of 5 weekdays, contrasts with 170d-by-170d sign consistency
for w,key in ((3,('pre_open','INVENTORIES',-1)),(2,('pre_open','INVENTORIES',-1)),(1,('after_close','PRODUCTION',-1)),(3,('after_close','GEOPOLITICS',1)),(2,('after_close','SUPPLY_DISRUPTION',1))):
    p=S.PRES[S.KEYS.index(key)]; print(w,key,[(round(R[k&p].mean()),round(R[k&~p].mean()),(k&p).sum(),(k&~p).sum()) for a in range(36,ND,170) for k in [(wd==w)&(idx>=a)&(idx<a+170)]])
