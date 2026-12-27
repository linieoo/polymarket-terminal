"""how well do Kalshi's translated chances alone, and half way to Polymarket's price, foresee the winner?  by hours.  kalscore2.py kind [new|old] [stations out]"""
import sys; A_=sys.argv; sys.argv=["x",A_[1],A_[2] if len(A_)>2 else "new",A_[3] if len(A_)>3 else "KLGA,KORD"]
from kalmove import *
W=X.w.values.astype(int); n=np.arange(len(W)); sg=lambda x:1/(1+np.exp(-x)); nor=lambda p:p/p.sum(1,keepdims=True); HB=((-14,-6),(-6,0),(0,5),(5,9),(9,11),(11,13),(13,15),(15,18)); out=[]
sc=lambda p,r:-np.log(np.clip(nor(np.clip(p,.002,1))[n[r],W[r]],.002,1)).mean()
print(f"{'':12s}"+" ".join(f"{a}..{b}".rjust(9) for a,b in HB))
for nm,p in (("Kalshi",P),("Polymarket",q),("half",sg(.5*lo(q)+.5*lo(P)))): print(f"{nm:12s}"+" ".join(f"{sc(p,(X.h.values>=a)&(X.h.values<b)):9.3f}" if ((X.h.values>=a)&(X.h.values<b)).sum()>50 else "        -" for a,b in HB))
