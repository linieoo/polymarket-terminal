"""Money bound by the days-ahead rule over time (v27: 4 h look back, "hit" on the normal curve)"""
import far9, numpy as np, pandas as pd, sys, json
from concurrent.futures import ProcessPoolExecutor
def one(a): return far9.book(a)[1]
if __name__=="__main__":
    for usd,w in ((20.,{}),(10.,dict(m=.01,q0=.03,y=0.)),(20.,dict(m=.01,q0=.03,y=0.))):
        for late in (0,1):
            J=[(k,c,dict(W=14400,H={"z":1},usd=usd,late=late,cap=1,**{"y":-.01,**w})) for k in ("above","between","hit","daily") for c in ("btc","eth")]
            with ProcessPoolExecutor(4) as ex: C=[x for r in ex.map(one,J) for x in r]
            C=pd.DataFrame(C,columns=["ts","d"]).sort_values("ts"); v=C.d.cumsum().values; t=C.ts.values; g=np.arange(t[0],t[-1],600); x=v[np.searchsorted(t,g,side="right")-1]; print(w,f"${usd:.0f} {'late ' if late else 'first'} money bound: mean ${x.mean():.0f}, 95% of the time under ${np.quantile(x,.95):.0f}, most ${x.max():.0f}",flush=True)
