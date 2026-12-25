"""Five chronological folds 510/170/170. Parameters picked on validation Sharpe among those not losing in training, then frozen."""
import json, sys, time, numpy as np, pandas as pd
from engine import simulate, metrics, ANN
import strategies as S
folds=[(36+170*k,546+170*k,716+170*k,886+170*k) for k in range(5)]
rows=[]; exps=[]; paths={}
ev=lambda E,a,b,**k: simulate(E,S.PX,a*12,b*12,**k)
for fam,(fn,grid) in S.F.items():
    Es=[fn(**p) for p in grid]
    for k,(a,v,t,z) in enumerate(folds):
        c=[]
        for p,E in zip(grid,Es):
            tr,va=metrics(ev(E,a,v)),metrics(ev(E,v,t)); c.append((tr,va)); exps.append(dict(family=fam,fold=k+1,params=json.dumps(p),train_sharpe=tr['sharpe'],val_sharpe=va['sharpe'],val_trades=va['trades']))
        best=max(range(len(c)),key=lambda j:(c[j][0]['sharpe']>0,c[j][1]['sharpe']))
        res=ev(Es[best],t,z); m=metrics(res); paths[fam,k]=res
        rows.append(dict(family=fam,fold=k+1,test=f'{S.h.timestamp[t*12].date()}..{S.h.timestamp[z*12-1].date()}',params=json.dumps(grid[best]),train_sharpe=c[best][0]['sharpe'],val_sharpe=c[best][1]['sharpe'],**{'test_'+x:y for x,y in m.items()}))
D=pd.DataFrame(rows); D.round(4).to_csv('../results/FOLD_RESULTS.csv',index=False); X=pd.DataFrame(exps); X.round(4).to_csv('../results/EXPERIMENT_LOG.csv',index=False)
import pickle; pickle.dump(paths,open('/tmp/mq_paths.pkl','wb'))
if __name__=='__main__':
    print('configs',sum(len(g) for _,g in S.F.values()),'evaluations',len(X))
    p=D.pivot(index='family',columns='fold',values='test_sharpe'); p['mean1-4']=p[[1,2,3,4]].mean(axis=1); q=D.pivot(index='family',columns='fold',values='test_trades'); 
    p['val5']=D[D.fold==5].set_index('family').val_sharpe; p['trades']=q.apply(lambda r:'/'.join(map(str,r)),axis=1); p['dd5']=D[D.fold==5].set_index('family').test_maxdd; p['net5']=D[D.fold==5].set_index('family').test_net
    print(p.sort_values('mean1-4',ascending=False).round(2).to_string()); print(D[D.fold==5][['family','params']].to_string())
