"""Final-candidate statistics + results/*.csv. Final strategy = INVENTORIES-FLIP, lot cap 12, 0.90 fraction."""
import json, numpy as np, pandas as pd, engine, strategies as S
from engine import simulate, metrics, ANN
from robust import sim_rate
engine.MAXPOS=12
ND=S.ND; E=S.day(S.INV); px=S.PX
out={}
# ---- fold table for the final fixed rule (blocks of 170 days from day 546; the 5 untouched test folds start at 716)
bl=[(a,a+170) for a in range(546,1566,170)]
rows=[]
for a,b in bl:
    m=metrics(simulate(E,px,a*12,b*12)); o=metrics(sim_rate(E,px,a*12,b*12,size=.9,cap=12,per_bar=2,per_window=4,window=2))
    rows.append(dict(block=f'{S.h.timestamp[a*12].date()}..{S.h.timestamp[b*12-1].date()}',days=f'{a}-{b}',ideal_sharpe=m['sharpe'],ideal_net=m['net'],ideal_dd=m['maxdd'],orderlevel_sharpe=o['sharpe'],orderlevel_net=o['net'],orderlevel_dd=o['maxdd'],trades=o['trades'],cost_pct=o['cost']))
B=pd.DataFrame(rows); B.round(3).to_csv('../results/FINAL_CANDIDATE_BLOCKS.csv',index=False); print(B.round(2).to_string())
a,b=1056,1566; res=sim_rate(E,px,a*12,b*12,size=.9,cap=12,per_bar=2,per_window=4,window=2); m=metrics(res); out['m510']={k:float(v) for k,v in m.items()}
print({k:round(float(v),2) for k,v in m.items()})
# trade log (order-level fills, 510 days)
tl=pd.DataFrame([dict(entry_bar=S.h.timestamp[min(t[0],len(S.h)-1)],exit_bar=S.h.timestamp[min(t[1],len(S.h)-1)],side='long' if t[2]>0 else 'short',pnl_usd=t[3]) for t in res['trades']]); tl.round(2).to_csv('../results/TRADE_LOG.csv',index=False)
d=res['r'].reshape(-1,12); dd=np.log1p(d).sum(1)
rng=np.random.default_rng(7); bs=[]
for _ in range(5000):
    j=(rng.integers(0,len(d)-5,34)[:,None]+np.arange(5)).ravel(); r=d[j].ravel(); w=np.cumprod(1+r); bs.append((r.mean()/r.std()*ANN,w[-1]-1,(1-w/np.maximum.accumulate(np.r_[1,w])[1:]).max()))
bs=np.array(bs); out['boot']=dict(sh=np.percentile(bs[:,0],[10,50,90]).tolist(),net=(100*np.percentile(bs[:,1],[10,50,90])).tolist(),dd=(100*np.percentile(bs[:,2],[50,90,99])).tolist(),p_loss=float((bs[:,1]<0).mean()))
bs2=[]
for _ in range(5000):
    j=(rng.integers(0,len(d)-5,len(d)//5)[:,None]+np.arange(5)).ravel(); r=d[j].ravel(); bs2.append(r.mean()/r.std()*ANN)
out['sh_ci']=np.percentile(bs2,[2.5,50,97.5]).tolist(); out['p_sh_le0']=float((np.array(bs2)<=0).mean())
out['sh_wo']=[float((x:=np.sort(dd)[:-k]).mean()/x.std()*252**.5) for k in (1,5,10)]
print(json.dumps(out,indent=1))
# ---- STRATEGY_COMPARISON / REJECTED from walk-forward
F=pd.read_csv('../results/FOLD_RESULTS.csv')
g=F.groupby('family').agg(mean_test_sharpe_f1_4=('test_sharpe',lambda x:x.iloc[:4].mean()),test_sharpe_f5=('test_sharpe','last'),mean_test_sharpe_all=('test_sharpe','mean'),min_fold_sharpe=('test_sharpe','min'),folds_positive=('test_sharpe',lambda x:int((x>0).sum())),mean_net_pct=('test_net','mean'),worst_dd_pct=('test_maxdd','max'),mean_trades=('test_trades','mean'),min_trades=('test_trades','min')).reset_index()
why={'BASE long only':'no edge: buy-and-hold has negative drift in this history','NEWS naive sentiment':'sentiment sign has no robust reaction (negative Sharpe in 4/5 folds); costs dominate','PRICE momentum':'no persistent momentum; Sharpe<0 on average','PRICE reversal':'no persistent reversal','PRICE breakout':'too few trades and negative mean','PRICE intraday trend':'1-bar-pair continuation vanished after day ~1000; DD 20%; costs','PRICE high-volume reversal':'positive in-sample, sign flips in the recent regime (recent high-volume days now continue)','PRICE vol-target momentum':'worst DD 23%, negative','PRICE gated alternation':'2-day cycle comes and goes; gate lags the regime; negative on average','NEWS Fri energy fixed':'best early rule (t=10) but decayed to ~0 after day ~1050; fails folds 3-5','NEWS Thu supply fixed':'decayed to ~0 after day ~1050; fails folds 3-5','NEWS Thu+Fri fixed':'decayed after day ~1050; negative in folds 3-5','NEWS Mon+Thu+Fri fixed':'inherits Thu/Fri decay (fold5 ~0)','NEWS Mon+Thu+Fri gated':'gate switches Thu/Fri off recently; only Mon part works: dominated by simpler inventories rule','NEWS adaptive selector':'too few trades per fold (17-60); weak late folds','HYBRID gated news + vol target':'early-fold performance comes from the decayed Thu/Fri rules; late folds ~1; complex','HYBRID gated news + gated alternation':'same decay problem + unstable alternation component','HYBRID gated news + intraday Thu/Fri':'negative in folds 4-5','HYBRID news agrees with momentum':'filter removes the signal, no gain','NEWS Mon inventories fixed':'works (Sharpe>1 in all 5 folds) but only 34 trades/fold and half the sample unused; dominated by all-days version','NEWS Mon-Wed inventories fixed':'dominated by all-days version (late-fold Sharpe lower)','NEWS inventories all days':'validation chose the long-flat variant in some folds -> lower; the full +-1 rule is the SELECTED one (parameter-free)','NEWS inventories all days gated':'gate never improved on the ungated rule','HYBRID inventories + gated Thu/Fri':'Thu/Fri overlay inactive since day ~1050 (1 trade day in 3 blocks): adds complexity, no recent value','HYBRID inventories + gated Thu/Fri + vol target':'no gain from vol targeting','HYBRID inventories agrees with 5d trend':'filter halves trades, lowers Sharpe'}
g['decision']=np.where(g.family=='NEWS inventories all days','SELECTED (as parameter-free +-1 INVENTORIES-FLIP)','REJECTED'); g['reason']=g.family.map(why).fillna('')
g=g.sort_values('mean_test_sharpe_all',ascending=False); g.round(3).to_csv('../results/STRATEGY_COMPARISON.csv',index=False)
fin=dict(family='FINAL: INVENTORIES-FLIP (cap 12, order-level fills)',mean_test_sharpe_f1_4=B['orderlevel_sharpe'].iloc[1:5].mean(),test_sharpe_f5=B['orderlevel_sharpe'].iloc[5],mean_test_sharpe_all=B['orderlevel_sharpe'].iloc[1:].mean(),min_fold_sharpe=B['orderlevel_sharpe'].iloc[1:].min(),folds_positive=int((B['orderlevel_sharpe'].iloc[1:]>0).sum()),mean_net_pct=B['orderlevel_net'].iloc[1:].mean(),worst_dd_pct=B['orderlevel_dd'].iloc[1:].max(),mean_trades=B.trades.iloc[1:].mean(),min_trades=B.trades.iloc[1:].min(),decision='SELECTED',reason='see FINAL_RECOMMENDATION.md')
pd.concat([pd.DataFrame([fin]),g]).round(3).to_csv('../results/STRATEGY_COMPARISON.csv',index=False)
g[g.decision=='REJECTED'][['family','mean_test_sharpe_all','min_fold_sharpe','folds_positive','worst_dd_pct','min_trades','reason']].round(3).to_csv('../results/REJECTED_STRATEGIES.csv',index=False)
print(g[['family','mean_test_sharpe_f1_4','test_sharpe_f5','mean_test_sharpe_all','min_fold_sharpe','decision']].round(2).to_string())
E
