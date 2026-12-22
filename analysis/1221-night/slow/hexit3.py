"""Which early exit makes the hourly bots calmest? Sale at the next price somebody sold at, 2+ s after the signal; $50 a buy, days as they were (raw)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from hexit2 import run,OLD,NEW
def day(P): return P.assign(D=P.ts//86400,rr=P.pnl/P.q*50).groupby("D").rr.sum()
def ev(R):
    P=pd.concat(R); y=P.pnl/P.q; x=P.h/P.q; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; f=(y-bb*x).mean(); D=[day(p) for p in R]; m=np.mean([d.mean() for d in D]); s=np.mean([d.std() for d in D]); w=np.mean([d.min() for d in D]); up=np.mean([(d>0).mean() for d in D])
    return f"sold {P.sold.mean():.2f} hold {P.hold.mean():4.1f} free {100*f:+.1f}% raw {100*y.mean():+.1f}% day {m:+5.0f} sd {s:3.0f} ratio {m/s:.2f} worst {w:5.0f} days up {100*up:.0f}%"
if __name__=="__main__":
    for nm,m,d,nxt in [("hold, 3c",.03,9,0)]+[(f"3c, sell at fair{100*d:+.0f}c",.03,d,2) for d in (-.02,-.01,0,.01,.02,.03,.05)]+[("5c, hold",.05,9,0),("5c, sell at fair+0c",.05,0,2),("5c, sell at fair+2c",.05,.02,2),("2c, hold",.02,9,0),("2c, sell at fair+0c",.02,0,2),("2c, sell at fair+2c",.02,.02,2)]:
        print(f"{nm:24s} OLD",ev([run(OLD[i],d,m=m,nxt=nxt) for i in (1,3)]),"| NEW",ev([run(NEW[i],d,m=m,nxt=nxt) for i in (1,3)]),flush=True)
