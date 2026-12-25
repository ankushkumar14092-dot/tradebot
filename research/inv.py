"""Dissect the INVENTORIES effect + volume/spread/range features. Days < 1396 only."""
import numpy as np, pandas as pd
from common import load, HOLD
h,n,C=load(); ND=len(h)//12; T=ND-HOLD
wd=h.weekday.values[::12]; O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4; P=(np.diff(C)*1e4).reshape(ND,12)
t=lambda x:(round(x.mean(),1),round(x.mean()/x.std()*len(x)**.5,1),len(x))
def dt(x,y): return round((x.mean()-y.mean())/np.sqrt(x.var()/len(x)+y.var()/len(y)),2)
g=n[(n.window=='pre_open')&(n.b==0)]
p=np.zeros(ND,bool); p[g[(g.category=='INVENTORIES')&(g.sg==-1)].d.unique()]=True
tr=np.arange(ND)<T
en=np.zeros(ND,bool); en[g[(g.category=='ENERGY_COSTS')&(g.sg==1)].d.unique()]=True
q=n[(n.window=='after_close')&(n.b==0)]; su=np.zeros(ND,bool); su[q[(q.category=='SUPPLY_DISRUPTION')&(q.sg==1)].d.unique()]=True
print('by weekday x era: present, absent, t(diff)')
for w in ['Mon','Tue','Wed','Thu','Fri']:
    for a,b in ((0,500),(500,1000),(1000,T)):
        m=(wd==w)&(np.arange(ND)>=a)&(np.arange(ND)<b); print(w,a,b,t(R[m&p]),t(R[m&~p]),dt(R[m&p],R[m&~p]),end=' | ')
    print()
print('correlation of presence dummies on Fri inv/en, Thu inv/su', np.corrcoef(p[tr&(wd=='Fri')],en[tr&(wd=='Fri')])[0,1], np.corrcoef(p[tr&(wd=='Thu')],su[tr&(wd=='Thu')])[0,1])
print('Fri split:',[(a,b,t(R[tr&(wd=='Fri')&(p==a)&(en==b)])) for a in (0,1) for b in (0,1)])
print('Thu split:',[(a,b,t(R[tr&(wd=='Thu')&(p==a)&(su==b)])) for a in (0,1) for b in (0,1)])
m=np.isin(wd,['Mon','Tue','Wed'])&tr
print('Mon-Wed hourly present',P[m&p].mean(0).round(1),'absent',P[m&~p].mean(0).round(1))
print('100d blocks Mon-Wed pnl t',[t(np.where(p,1,-1)[a:a+100][m[a:a+100]]*R[a:a+100][m[a:a+100]])[:2] for a in range(0,T,100)])
# all presence rules, conditional on weekday, per era; look for on/off switching rules
rows=[]
for w in ['Mon','Tue','Wed','Thu','Fri']:
  for win in ('pre_open','after_close'):
    gg=n[(n.window==win)&(n.b==0)]
    for cat in n.category.unique():
      for sen in (1,-1):
        z=np.zeros(ND,bool); z[gg[(gg.category==cat)&(gg.sg==sen)].d.unique()]=True
        for a in range(0,T-99,100):
          k=(np.arange(ND)>=a)&(np.arange(ND)<min(a+200,T))&(wd==w); x,y=R[k&z],R[k&~z]
          if min(len(x),len(y))>=5: rows.append((w,win,cat,sen,a,len(x),len(y),x.mean(),y.mean(),dt(x,y)))
D=pd.DataFrame(rows,columns='day win cat sen start np na mp ma t'.split())
D=D[~(((D.day=='Fri')&(D.cat=='ENERGY_COSTS')&(D.win=='pre_open')&(D.sen==1))|((D.day=='Thu')&(D.cat=='SUPPLY_DISRUPTION')&(D.win=='after_close')&(D.sen==1)))]
print(len(D),'windowed tests (known rules removed)'); print(D.sort_values('t',key=abs,ascending=False).head(12).round(1).to_string())
# volume, spread, range features
V=h.volume_lots.values.reshape(ND,12); S=h.avg_spread_usd.values.reshape(ND,12); H=h.high.values.reshape(ND,12); Lw=h.low.values.reshape(ND,12); cl=h.close.values.reshape(ND,12); op=h.open.values.reshape(ND,12)
z=lambda x,k=20:(x-pd.Series(x).rolling(k).mean().shift(1).values)
F={'vol':V.sum(1).astype(float),'spr':S.mean(1),'rng':np.log(H.max(1)/Lw.min(1)),'clv':(cl[:,-1]-Lw.min(1))/(H.max(1)-Lw.min(1))-.5,
 'signed vol':(np.sign(P)*V).sum(1).astype(float),'volimb last':np.sign(P[:,-1])*V[:,-1]}
print('daily features -> next-day return: corr full / 1000+; feature-gated momentum')
for k,x in F.items():
    f=z(x) if k in('vol','spr','rng') else x
    f=np.r_[np.nan,f[:-1]]; out=[]
    for a in (25,1000):
        s=slice(a,T); y=R[s]; prev=np.r_[np.nan,R[:-1]][s]; N=T-a
        out+= [round(np.corrcoef(f[s],y)[0,1]*N**.5,2), round(np.corrcoef(f[s]*prev,y)[0,1]*N**.5,2)]
    print(k,'t:',out)
v=V.ravel().astype(float); r=P.ravel(); sp=S.ravel(); clv=((cl-Lw)/np.maximum(H-Lw,1e-9)-.5).ravel(); 
wu=((H-np.maximum(cl,op))-(np.minimum(cl,op)-Lw)).ravel()/cl.ravel()*1e4
for nm,f in (('v*r',np.sign(r)*(v-v.mean())),('spread*r',np.sign(r)*(sp-sp.mean())),('clv',clv),('wick',wu),('vol',v),('spr',sp)):
    print('hourly',nm,[(k,round(np.corrcoef(f[a*12:T*12-k],r[a*12+k:T*12])[0,1]*((T-a)*12)**.5,1)) for a in (0,1000) for k in (1,2,3,6,12)])
