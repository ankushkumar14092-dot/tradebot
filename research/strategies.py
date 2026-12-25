"""All candidate families. Each returns a bar-grid exposure array for a parameter dict. Everything is causal:
the value for day d uses closes of days < d and headlines tradable no later than day d's 08:00 open."""
import numpy as np, pandas as pd
from common import load
h,n,C=load(); PX=np.exp(C); ND=len(h)//12
WD=h.timestamp.dt.weekday.values[::12]; O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4; P=(np.diff(C)*1e4).reshape(ND,12)
VOL=h.volume_lots.values.reshape(ND,12).sum(1).astype(float)
g=n[n.b==0]; g=g[g.window!='intraday']; CATS=sorted(n.category.unique())
KEYS=[(w,c,s) for w in ('pre_open','after_close') for c in CATS for s in (1,-1)]
PRES=np.zeros((len(KEYS),ND),bool)
for k,(w,c,s) in enumerate(KEYS): PRES[k,g[(g.window==w)&(g.category==c)&(g.sg==s)].d.unique()]=True
def day(x):   # day signal -> bar grid (hold open to close; same target next day = no turnover)
    E=np.full(ND*12,np.nan); E[::12]=np.nan_to_num(x); return E
def pres(w,c,s): return np.where(PRES[KEYS.index((w,c,s))],1.,-1.)
FRI=np.where(WD==4,pres('pre_open','ENERGY_COSTS',1),0.); THU=np.where(WD==3,-pres('after_close','SUPPLY_DISRUPTION',1),0.)
INV=pres('pre_open','INVENTORIES',-1); MON=np.where(WD==0,INV,0.)
def gate(sig,L,thr):
    """Trade sig only while the t-statistic of its last L active days exceeds thr (past days only)."""
    out=np.zeros(ND); pn=[]
    for d in range(ND):
        if sig[d]==0: continue
        x=np.array(pn[-L:])
        if len(x)>=min(L,10) and x.std()>0 and x.mean()/x.std()*len(x)**.5>thr: out[d]=sig[d]
        pn.append(sig[d]*R[d])
    return out
_c={}
def selector(L,thr,top):
    """Adaptive: on each weekday rank all 36 presence rules by trailing contrast t-stat (last L same weekdays); follow the best."""
    if (L,thr,top) in _c: return _c[L,thr,top]
    S=np.where(PRES,1.,-1.); out=np.zeros(ND)
    for w in range(5):
        D=np.flatnonzero(WD==w)
        for j in range(L,len(D)):
            y=R[D[j-L:j]]; X=S[:,D[j-L:j]]; m=(X>0).sum(1); ok=(m>=4)&(L-m>=4)
            up=np.where(X>0,y,0).sum(1)/np.maximum(m,1); dn=np.where(X<0,y,0).sum(1)/np.maximum(L-m,1)
            f=np.where(X>0,up[:,None],dn[:,None]); s=np.sqrt(((y-f)**2).sum(1)/(L-2)); t=(up-dn)/(s*np.sqrt(1/np.maximum(m,1)+1/np.maximum(L-m,1)))
            t=np.where(ok,t,0); best=np.argsort(-abs(t))[:top]; v=0.
            for k in best:
                if abs(t[k])>thr: v+=np.sign(t[k])*S[k,D[j]]
            out[D[j]]=np.sign(v)
    _c[L,thr,top]=out; return out
def cyc(L,thr):   # generic 2-day alternation, evidence gated
    y=np.r_[0,-np.sign(R[:-1])]; return gate(y,L,thr)
def mom(k): x=np.zeros(ND); x[k:]=np.sign(O[k:]-O[:-k]); return x
def intraday(k,only=None):
    E=np.full((ND,12),np.nan); E[:,0]=0; E[:,k]=np.sign(P[:,:k].sum(1)); 
    if only is not None: E[~np.isin(WD,only),k]=0
    return E.ravel()
def naive_news(cat,hold):
    E=np.full(ND*12,np.nan); q=n if cat is None else n[n.category==cat]; s=q.groupby('i').apply(lambda e:(e.sg*e.strength).sum(),include_groups=False)
    end=-1
    v=s.to_dict()
    for i in range(ND*12):
        if i in v and v[i]!=0: E[i]=np.sign(v[i]); end=i+hold
        elif i==end: E[i]=0
    return E
def volrev(q):
    f=VOL/pd.Series(VOL).rolling(20).mean().shift(1).values; x=np.zeros(ND); x[1:]=np.where(f[:-1]>q,-np.sign(R[:-1]),0); return x
def voltgt(x,tgt):
    s=pd.Series(R).rolling(20).std().shift(1).values; return x*np.nan_to_num(np.clip(tgt/s,.2,1))
def brk(k):
    x=np.zeros(ND); hi=pd.Series(O).rolling(k).max().shift(1).values; lo=pd.Series(O).rolling(k).min().shift(1).values; p=0
    for d in range(k+1,ND): p=1 if O[d]>hi[d] else -1 if O[d]<lo[d] else p; x[d]=p
    return x
def overlay(L,thr):
    o=gate(FRI,L,thr)+gate(THU,L,thr); return np.where(o!=0,o,INV)
comb=lambda *a: np.clip(sum(a),-1,1)
F={
 'BASE long only':(lambda:day(np.ones(ND)),[{}]),
 'NEWS naive sentiment':(naive_news,[dict(cat=c,hold=k) for c in [None]+CATS for k in (3,12)]),
 'NEWS Fri energy fixed':(lambda:day(FRI),[{}]),
 'NEWS Thu supply fixed':(lambda:day(THU),[{}]),
 'NEWS Thu+Fri fixed':(lambda:day(FRI+THU),[{}]),
 'NEWS Mon inventories fixed':(lambda:day(MON),[{}]),
 'NEWS Mon-Wed inventories fixed':(lambda:day(np.where(WD<3,INV,0)),[{}]),
 'NEWS Mon+Thu+Fri fixed':(lambda:day(FRI+THU+MON),[{}]),
 'NEWS Mon+Thu+Fri gated':(lambda L,thr:day(gate(FRI,L,thr)+gate(THU,L,thr)+gate(MON,L,thr)),[dict(L=L,thr=t) for L in (12,20,30) for t in (0,.5,1,1.5,2)]),
 'NEWS adaptive selector':(lambda L,thr,top:day(selector(L,thr,top)),[dict(L=L,thr=t,top=k) for L in (20,30,40,60) for t in (2.5,3,3.5,4) for k in (1,)]),
 'PRICE momentum':(lambda k:day(mom(k)),[dict(k=k) for k in (1,2,5,10,20,60,120)]),
 'PRICE reversal':(lambda k:day(-mom(k)),[dict(k=k) for k in (1,2,5,10,20,60,120)]),
 'PRICE breakout':(lambda k:day(brk(k)),[dict(k=k) for k in (10,20,40,80)]),
 'PRICE intraday trend':(lambda k:intraday(k),[dict(k=k) for k in range(1,9)]),
 'PRICE high-volume reversal':(lambda q:day(volrev(q)),[dict(q=q) for q in (1.1,1.2,1.3,1.4)]),
 'PRICE gated alternation':(lambda L,thr:day(cyc(L,thr)),[dict(L=L,thr=t) for L in (20,40,60) for t in (.5,1,1.5)]),
 'PRICE vol-target momentum':(lambda k,tgt:day(voltgt(mom(k),tgt)),[dict(k=k,tgt=t) for k in (5,20,60) for t in (80,120)]),
 'HYBRID gated news + vol target':(lambda L,thr,tgt:day(voltgt(gate(FRI,L,thr)+gate(THU,L,thr)+gate(MON,L,thr),tgt)),[dict(L=L,thr=t,tgt=v) for L in (12,20,30) for t in (.5,1,1.5) for v in (80,120)]),
 'HYBRID gated news + intraday Thu/Fri':(lambda L,thr,k:np.where(np.isfinite(intraday(k,[3,4]))&np.repeat(np.isin(WD,[3,4])&(comb(gate(FRI,L,thr)+gate(THU,L,thr))==0),12),intraday(k,[3,4]),day(gate(FRI,L,thr)+gate(THU,L,thr)+gate(MON,L,thr))),[dict(L=20,thr=t,k=k) for t in (.5,1) for k in (3,4)]),
 'HYBRID news agrees with momentum':(lambda k:day(np.where(np.sign(FRI+THU+MON)==mom(k),FRI+THU+MON,0)),[dict(k=k) for k in (1,5,20)]),
 'HYBRID gated news + gated alternation':(lambda L,thr:day(np.where(gate(FRI,L,thr)+gate(THU,L,thr)+gate(MON,L,thr)!=0,gate(FRI,L,thr)+gate(THU,L,thr)+gate(MON,L,thr),cyc(2*L,1.5))),[dict(L=L,thr=t) for L in (12,20,30) for t in (.5,1,1.5)]),
 'NEWS inventories all days':(lambda wl:day(np.where(INV>0,wl,-1.)),[dict(wl=w) for w in (0.,.5,1.)]),
 'NEWS inventories all days gated':(lambda L,thr:day(gate(INV,L,thr)),[dict(L=L,thr=t) for L in (40,80,120) for t in (-.5,0,.5)]),
 'HYBRID inventories + gated Thu/Fri':(lambda L,thr:day(overlay(L,thr)),[dict(L=L,thr=t) for L in (8,12,20) for t in (1,1.5,2,2.5)]),
 'HYBRID inventories + gated Thu/Fri + vol target':(lambda L,thr,tgt:day(voltgt(overlay(L,thr),tgt)),[dict(L=L,thr=t,tgt=v) for L in (12,20) for t in (1.5,2) for v in (100,130)]),
 'HYBRID inventories agrees with 5d trend':(lambda k:day(np.where(np.sign(INV)==mom(k),INV,0)),[dict(k=k) for k in (1,5,20)]),
}
