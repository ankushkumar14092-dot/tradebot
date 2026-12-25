"""Stress suite for the selected family. All windows chronological. Outputs results/ROBUSTNESS.csv"""
import numpy as np, pandas as pd, strategies as S
from engine import metrics, simulate, LOT, FEE, ANN, MAXPOS, lots_for
ND=S.ND
def sim_rate(E,px,a,b,size=.9,cap=20,fee=FEE,per_bar=3,per_window=5,window=3,delay=0):
    """Order-level fill model: 5-lot clips, <=per_bar clips each bar and <=per_window per `window` bars (slow server)."""
    cash=eq=1e6; pos=goal=0; sgn=0.; r=[]; ps=[]; used=[]; tr=[]; base=1e6; t0=0; cost=0
    for i in range(a,b):
        e=E[i-delay] if i-delay>=a else np.nan
        if np.isfinite(e) and e!=sgn: sgn=e; g=lots_for(e*size,cash+pos*LOT*px[i],px[i],fee); goal=int(np.sign(g)*min(cap,abs(g)))
        n=0
        while pos!=goal and n<per_bar and sum(used[-(window-1):])+n<per_window:
            d=int(np.clip(goal-pos,-5,5)); 
            if pos and pos*(pos+d)<0: pass
            c=abs(d)*LOT*px[i]*fee; old=pos; cash-=d*LOT*px[i]+c; cost+=c; pos+=d; n+=1
            if old and old*pos<=0:
                v=cash+pos*LOT*px[i]
                if i>t0: tr.append((t0,i,int(np.sign(old)),v-base))
                base=v; t0=i
            elif old==0: t0=i
        used.append(n); new=cash+pos*LOT*px[i+1]
        if i==b-1 and pos: c=abs(pos)*LOT*px[b]*fee; new-=c; tr.append((t0,b,int(np.sign(pos)),new-base))
        r.append(new/eq-1); eq=new; ps.append(pos)
    return dict(r=np.array(r),trades=tr,cost=cost,clips=sum(used),pos=np.array(ps),equity=eq)
if __name__=='__main__':
    E0=S.day(S.INV); final=dict(L=12,thr=2.)
    print('--- overlay parameter sensitivity: Sharpe by test block (days 546.., 170 each)'); 
    bl=[(a,a+170) for a in range(546,1566,170)]
    for L in (8,12,16,20,30):
        for thr in (1,1.5,2,2.5,3): 
            E=S.day(S.overlay(L,thr)); print(L,thr,[round(metrics(simulate(E,S.PX,a*12,b*12))['sharpe'],2) for a,b in bl],end=' | ')
        print()
    print('base only',[round(metrics(simulate(E0,S.PX,a*12,b*12))['sharpe'],2) for a,b in bl])
    E=S.day(S.overlay(**final)); o=S.gate(S.FRI,**final)+S.gate(S.THU,**final); print('overlay active days per block',[int((o[a:b]!=0).sum()) for a,b in bl],'pnl bps',[round(float((o*S.R)[a:b].sum())) for a,b in bl])
    rows=[]
    def rep(name,f):
        m=[metrics(f(a*12,b*12)) for a,b in bl]; rows.append(dict(test=name,**{f'sh_{k+2 if 0 else a}':x['sharpe'] for k,((a,b),x) in enumerate(zip(bl,m))},late3_sharpe=np.mean([x['sharpe'] for x in m[-3:]]),late3_net=np.mean([x['net'] for x in m[-3:]]),worst_dd=max(x['maxdd'] for x in m),min_trades=min(x['trades'] for x in m)))
    rep('ideal fills',lambda a,b:simulate(E,S.PX,a,b))
    for cap in (8,10,12,15,20): rep(f'order-level fills cap {cap}',lambda a,b:sim_rate(E,S.PX,a,b,cap=cap))
    for cap in (12,20): rep(f'order-level + 1 bar late cap {cap}',lambda a,b:sim_rate(E,S.PX,a,b,cap=cap,delay=1))
    rep('very slow: 1 clip/bar cap 20',lambda a,b:sim_rate(E,S.PX,a,b,per_bar=1))
    rep('1 bar delay',lambda a,b:simulate(E,S.PX,a,b,delay=1)); rep('3 bar delay',lambda a,b:simulate(E,S.PX,a,b,delay=3))
    rep('2x cost',lambda a,b:simulate(E,S.PX,a,b,fee=2*FEE)); rep('3x cost',lambda a,b:simulate(E,S.PX,a,b,fee=3*FEE)); rep('2x cost + 1 bar late',lambda a,b:simulate(E,S.PX,a,b,fee=2*FEE,delay=1))
    x=S.overlay(**final)
    rep('long only',lambda a,b:simulate(S.day(np.maximum(x,0)),S.PX,a,b)); rep('short only',lambda a,b:simulate(S.day(np.minimum(x,0)),S.PX,a,b))
    rep('half exposure',lambda a,b:simulate(E*.5,S.PX,a,b)); rep('base only (ablate Thu/Fri)',lambda a,b:simulate(E0,S.PX,a,b)); rep('overlay only (ablate inventories)',lambda a,b:simulate(S.day(o),S.PX,a,b))
    for c in S.CATS:
        if c!='INVENTORIES': rep(f'placebo: {c} negative',lambda a,b:simulate(S.day(S.pres('pre_open',c,-1)),S.PX,a,b))
    rng=np.random.default_rng(3)
    for q in (.1,.2):
        ys=[np.where(rng.random(ND)<q,-x,x) for _ in range(20)]
        ms=np.array([[metrics(simulate(S.day(y),S.PX,a*12,b*12))['sharpe'] for a,b in bl] for y in ys]).mean(0); rows.append(dict(test=f'{q:.0%} of signals flipped (mean of 20)',**{f'sh_{a}':v for (a,b),v in zip(bl,ms)},late3_sharpe=ms[-3:].mean()))
    D=pd.DataFrame(rows); D.round(3).to_csv('../results/ROBUSTNESS.csv',index=False); print(D.round(2).to_string())
    # concentration, bootstrap, rolling sessions on the post-regime period 1056..1566
    a,b=1056,1566; res=sim_rate(E,S.PX,a*12,b*12); m=metrics(res); print({k:round(float(v),2) for k,v in m.items()})
    d=res['r'].reshape(-1,12); dd=np.log1p(d).sum(1); s=np.sort(dd)[::-1]
    print('Sharpe w/o best 1/5/10 days',[round((x:=np.sort(dd)[:-k]).mean()/x.std()*252**.5,2) for k in (1,5,10)])
    bs=[]; 
    for _ in range(4000):
        j=(rng.integers(0,len(d)-5,len(d)//5)[:,None]+np.arange(5)).ravel(); r=d[j].ravel(); bs.append(r.mean()/r.std()*ANN)
    print('5-day block bootstrap Sharpe 2.5/50/97.5%',np.percentile(bs,[2.5,50,97.5]).round(2),'P(<=0)',np.mean(np.array(bs)<=0))
    bs=[]
    for _ in range(4000):
        j=(rng.integers(0,len(d)-5,34)[:,None]+np.arange(5)).ravel(); r=d[j].ravel(); w=np.cumprod(1+r); bs.append((r.mean()/r.std()*ANN,w[-1]-1,(1-w/np.maximum.accumulate(np.r_[1,w])[1:]).max()))
    bs=np.array(bs); print('one 170-day session: Sharpe 10/50/90',np.percentile(bs[:,0],[10,50,90]).round(2),'net %',(100*np.percentile(bs[:,1],[10,50,90])).round(1),'maxDD % 50/90/99',(100*np.percentile(bs[:,2],[50,90,99])).round(1),'P(net<0)',np.mean(bs[:,1]<0).round(3))
    v=pd.Series(S.R).rolling(20).std().shift(1).values[a:b]; md=np.median(v); print('low/high vol Sharpe',[round(dd[k].mean()/dd[k].std()*252**.5,2) for k in (v<=md,v>md)]); 
    pre=S.g[S.g.window=='pre_open']; c=np.bincount(pre.d,minlength=ND); print('days with zero pre-open headlines:',(c==0).sum(),'min',c.min(),'after_close zero',(np.bincount(S.g[S.g.window=='after_close'].d,minlength=ND)==0).sum()); print('mean ret on zero-preopen days',S.R[c==0].mean())
