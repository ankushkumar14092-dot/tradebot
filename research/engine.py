"""Deterministic lot-level replay of the documented rules.
E[i] = target exposure fraction to hold from the OPEN of bar i (decided on information available at that open).
NaN = keep the current lots. Lots are sized once, when the target changes (as the template does)."""
import numpy as np
LOT, FEE, CLIP, MAXPOS = 25, 0.00025, 5, 20
ANN = (12*252)**.5
def lots_for(frac, equity, px, fee=FEE):
    if not np.isfinite(frac) or frac == 0: return 0
    q = px*(1+np.sign(frac)*fee)
    return int(np.sign(frac)*min(MAXPOS, np.floor(abs(min(1, max(-1, frac)))*equity/(LOT*q)+1e-9)))
def simulate(E, px, a, b, fee=FEE, delay=0, cap0=1e6):
    """Bars [a,b) ; px[i]=open of bar i, px[b]=final close. Returns dict with hourly returns and trades."""
    eq=cap0; cash=cap0; pos=0; target=0.0; rets=np.empty(b-a); trades=[]; cost=0.; clips=0; base=cap0; t0=None; gross=0.
    ps=np.empty(b-a,int)
    def fill(new,p,i):
        nonlocal cash,pos,cost,clips,base,t0
        while pos!=new:
            # flatten first on reversals, so closed trades are booked correctly
            goal = 0 if pos*new<0 else new
            d=goal-pos; c=abs(d)*LOT*p*fee; cash-=d*LOT*p+c; cost+=c; clips+=int(np.ceil(abs(d)/CLIP))
            old=pos; pos=goal
            if old==0: t0=i; base_eq=cash+pos*LOT*p; 
            if goal==0 and i>t0: trades.append((t0,i,int(np.sign(old)),cash-base)); base=cash
            elif goal==0: base=cash
    for i in range(a,b):
        j=i-delay; e=E[j] if j>=a else np.nan
        if np.isfinite(e) and e!=target:
            target=e; fill(lots_for(e,cash+pos*LOT*px[i],px[i],fee),px[i],i)
        ps[i-a]=pos
        new=cash+pos*LOT*px[i+1]
        if i==b-1 and pos: fill(0,px[b],b); new=cash
        rets[i-a]=new/eq-1; eq=new
    return dict(r=rets,trades=trades,cost=cost,clips=clips,pos=ps,equity=eq)
def metrics(res, cap0=1e6):
    r=res['r']; w=np.cumprod(1+r); pk=np.maximum.accumulate(np.r_[1,w])[1:]; dd=float((1-w/pk).max()); s=r.std()
    pn=np.array([t[3] for t in res['trades']]); sd=np.array([t[2] for t in res['trades']]); win=pn[pn>0]; los=pn[pn<=0]
    down=np.sqrt((np.minimum(r,0)**2).mean()); yrs=len(r)/(12*252); net=w[-1]-1
    streak=m=0
    for x in pn: streak=streak+1 if x<=0 else 0; m=max(m,streak)
    return dict(net=100*net,gross=100*(net+res['cost']/cap0),cost=100*res['cost']/cap0,sharpe=r.mean()/s*ANN if s else 0.,
      sortino=r.mean()/down*ANN if down else 0.,maxdd=100*dd,calmar=((1+net)**(1/yrs)-1)/dd if dd else 0.,trades=len(pn),
      win=100*len(win)/max(1,len(pn)),pf=win.sum()/max(1e-9,-los.sum()) if len(pn) else 0.,avgwin=win.mean() if len(win) else 0.,
      avgloss=los.mean() if len(los) else 0.,expectancy=pn.mean() if len(pn) else 0.,long=pn[sd>0].sum() if len(pn) else 0.,
      short=pn[sd<0].sum() if len(pn) else 0.,util=100*np.mean(res['pos']!=0),maxloss_run=m,
      top3share=np.sort(pn)[-3:].sum()/pn.sum() if len(pn)>3 and pn.sum()>0 else np.nan)
