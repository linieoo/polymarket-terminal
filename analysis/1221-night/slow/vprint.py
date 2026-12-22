import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import port
for per in ("old","new"):
    S,days=port.sets(per)
    for nm,r in S.items():
        y=r.pnl/r.q; x=r.h/r.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; r=r.assign(f=y-b*x); print(per,nm,{f"${a}-{c}":f"{100*g.f.mean():+.1f}% ({len(g)})" for a,c in ((0,10),(10,25),(25,50),(50,100),(100,250),(250,1e5)) for g in [r[(r.avail>=a)&(r.avail<c)]] if len(g)>9})
