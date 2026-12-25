import numpy as np, pandas as pd, strategies as S
from scipy import stats
r=np.diff(S.C)*1e4; R=S.R; D=np.diff(np.r_[S.C[0],S.C[np.arange(S.ND)*12+12]])*1e4
print('hourly sd %.1f kurt %.2f skew %.2f | 08:00 sd %.1f | other %.1f'%(r.std(),stats.kurtosis(r),stats.skew(r),S.P[:,0].std(),S.P[:,1:].std()))
print('daily(close-close) sd %.0f kurt %.2f | open-close sd %.0f mean %.2f | mean hourly %.2f bps total log %.3f'%(D.std(),stats.kurtosis(D),R.std(),R.mean(),r.mean(),S.C[-1]-S.C[0]))
print('price min/max',S.PX.min().round(1),S.PX.max().round(1),'max daily move bps',np.abs(D).max().round(0),'worst/best hourly',r.min().round(0),r.max().round(0))
print('abs ac daily 1..5',[round(np.corrcoef(abs(D[:-k]),abs(D[k:]))[0,1],2) for k in range(1,6)])
print('Ljung-Box daily 10 lags p',stats.chi2.sf(len(D)*(len(D)+2)*sum(np.corrcoef(D[:-k],D[k:])[0,1]**2/(len(D)-k) for k in range(1,11)),10))
print('gaps: 08:00 bar sd vs others ratio',S.P[:,0].std()/S.P[:,1:].std())
# regimes by thirds
for a,b in ((0,520),(520,1040),(1040,1566)): print(a,b,'drift bps/day %.1f sd %.0f'%(D[a:b].mean(),D[a:b].std()))
n=S.n; print(n.groupby('window').size().to_dict(), n.groupby('category').strength.mean().round(2).to_dict())
print('headlines per day by window mean', (n.groupby(['d','window']).size().unstack().mean()).round(1).to_dict())
q=pd.qcut(n.strength,5,labels=False); MU=np.diff(S.C).mean(); k=12; f=((S.C[np.minimum(n.i+k,len(S.C)-1)]-S.C[n.i])-k*MU)*1e4*n.sg
print('strength quintile signed 12h mean',f.groupby(q).mean().round(2).to_dict())
print('inventories counts', len(n[(n.category=='INVENTORIES')]), 'pre_open neg days share', S.INV.clip(0).mean().round(3))
