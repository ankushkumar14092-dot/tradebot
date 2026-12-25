import numpy as np, pandas as pd, strategies as S
from scipy.stats import norm
wd=S.WD; R=S.R; ND=S.ND
def con(m,p): x,y=R[m&p],R[m&~p]; return (x.mean()-y.mean())/np.sqrt(x.var(ddof=1)/len(x)+y.var(ddof=1)/len(y)) if min(len(x),len(y))>4 else 0
idx=np.arange(ND); rows=[]
for a in (0,546,1050):
    for w in range(5):
        for k,key in enumerate(S.KEYS): rows.append((a,w,*key,con((idx>=a)&(wd==w),S.PRES[k])))
D=pd.DataFrame(rows,columns='from wd win cat sen t'.split())
for a,q in D.groupby('from'): print('from',a,'Bonf',round(norm.isf(.025/180),2)); print(q.sort_values('t',key=abs,ascending=False).head(7).round(2).to_string(header=False))
m=wd==0; p=S.PRES[S.KEYS.index(('pre_open','INVENTORIES',-1))]; pn=S.MON*R
print('Mon rule: overall t',pn[m].mean()/pn[m].std()*m.sum()**.5,'by 170d', [(round(pn[a:a+170][m[a:a+170]].mean(),1)) for a in range(36,ND,170)])
print('halves of side: present long', R[m&p].mean(), 'absent short', -R[m&~p].mean(), 'from 546:',R[m&p&(idx>=546)].mean(),-R[m&~p&(idx>=546)].mean())
# permutation: shuffle presence labels among Mondays, take MAX |t| over the 180-rule table => family-wise p
rng=np.random.default_rng(0); obs=abs(con(m,p)); mx=[]
for _ in range(1000):
    RR=R.copy()
    for w in (0,1,2): j=np.flatnonzero(wd==w); RR[j]=R[rng.permutation(j)]
    b=0
    for w in (0,1,2):
        j=np.flatnonzero(wd==w); y=RR[j]; X=S.PRES[:,j]; a=X.sum(1); ok=(a>14)&(len(j)-a>14); u=(X*y).sum(1)/np.maximum(a,1); v=((~X)*y).sum(1)/np.maximum(len(j)-a,1)
        su=((X*y**2).sum(1)/np.maximum(a,1)-u**2)/np.maximum(a-1,1); sv=(((~X)*y**2).sum(1)/np.maximum(len(j)-a,1)-v**2)/np.maximum(len(j)-a-1,1)
        b=max(b,np.where(ok,abs(u-v)/np.sqrt(np.maximum(su+sv,1e-9)),0).max())
    mx.append(b)
print('Mon rule contrast t',round(obs,2),'family-wise permutation p (Mon-Wed table, 108 rules)',np.mean(np.array(mx)>=obs))
