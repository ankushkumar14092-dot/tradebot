"""Alternation / cycle diagnostics by block on days < 1396, plus periodogram of daily returns (generic, no phase fitting)."""
import numpy as np
from common import load, HOLD
h,n,C=load(); ND=len(h)//12; T=ND-HOLD
O=C[np.arange(ND)*12]; R=(C[np.arange(ND)*12+12]-O)*1e4
for a in range(0,T-60,100):
    x=R[a:min(a+100,T)]; z=(x-x.mean())/x.std(); p=abs(np.fft.rfft(z,1000))**2/len(z); f=np.fft.rfftfreq(1000)
    b=f>.02; k=np.argmax(np.where(b,p,0)); print(a,'peak period %.2f d power %.1f (noise max ~%.1f)'%(1/f[k],p[k],np.log(50)+2), 'alt ac', [round(np.corrcoef(x[:-k],x[k:])[0,1],2) for k in range(1,9)])
