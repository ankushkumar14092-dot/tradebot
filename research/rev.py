import numpy as np, pandas as pd
from common import load, HOLD
h,n,C=load(); ND=len(h)//12; T=ND-HOLD
wd=h.weekday.values[::12]; O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4; P=(np.diff(C)*1e4).reshape(ND,12)
V=h.volume_lots.values.reshape(ND,12).astype(float)
t=lambda x:(round(float(x.mean()),1),round(float(x.mean()/x.std()*len(x)**.5),1),len(x)) if len(x)>3 else None
def ratio(x,k): return x/pd.Series(x).rolling(k).mean().shift(1).values
rng=np.log(h.high.values.reshape(ND,12).max(1)/h.low.values.reshape(ND,12).min(1))
sd=pd.Series(R).rolling(20).std().shift(1).values
idx=np.arange(ND)
for nm,f in (('vol',ratio(V.sum(1),20)),('rng',ratio(rng,20)),('|ret|/sd',abs(R)/sd)):
    print('==',nm,'quantiles',np.nanquantile(f[:T],[.2,.4,.6,.8]).round(2))
    q=np.digitize(f,np.nanquantile(f[25:T],[.2,.4,.6,.8]))
    for era in ((25,500),(500,1000),(1000,T)):
        print(era,'continuation by quintile lag1',[t((np.sign(R[:-1])*R[1:])[(idx[1:]>=era[0])&(idx[1:]<era[1])&(q[:-1]==k)&(idx[:-1]>=25)])  for k in range(5)])
    m=(q==4)&(idx>=25)
    print('top quintile, 100d blocks lag1',[t((np.sign(R[:-1])*R[1:])[(idx[1:]>=a)&(idx[1:]<min(a+100,T))&m[:-1]]) for a in range(0,T,100)])
    print('lag 2..5 recent',[t((np.sign(R[:-L])*R[L:])[(idx[L:]>=1000)&(idx[L:]<T)&m[:-L]]) for L in range(2,6)])
    j=np.flatnonzero(m[:-1])+1; j=j[(j>=1000)&(j<T)]; print('hourly recent',(np.sign(R[j-1])[:,None]*P[j]).mean(0).round(1))
# hourly analogue: big bar -> next k bars, recent
r=P.ravel(); s=pd.Series(r).rolling(120).std().shift(1).values; vr=ratio(V.ravel(),120)
for nm,f in (('absret',abs(r)/s),('vol',vr)):
    for thr in (1.5,2,2.5,3):
        for a0,b0 in ((0,1000),(1000,T)):
            i=np.flatnonzero(f>thr); i=i[(i>=max(120,a0*12))&(i<b0*12-24)]
            print(nm,thr,a0,[ (k,*t(np.sign(r[i])*(C[i+1+k]-C[i+1])*1e4)[:2]) for k in (1,2,3,6,12,24)],len(i))
