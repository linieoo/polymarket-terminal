"""Daily profit of v25 (all of the usual gap out, 2c, sold at the fair price) for the chart: near8.py -> far/near.pkl"""
import json, pandas as pd, calm2
from concurrent.futures import ProcessPoolExecutor
def go(o): R=[calm2.one((c,o)) for c in ("btc","eth","sol","xrp")]; return sum(r[0] for r in R), sum(r[1] for r in R)
if __name__=="__main__":
    J={(u,l):{"new":1,"lam":1,"quiet":.02,"busy":.02,"yt":0.,"usd":u,**({"late":1} if l else {})} for u in (20,50) for l in (0,1)}
    with ProcessPoolExecutor(4) as ex: R=dict(zip(J,ex.map(go,J.values())))
    pd.to_pickle({k:v[0] for k,v in R.items()},"far/near.pkl")
    import numpy as np
    for k,(x,p) in R.items(): print(k,f"{x.mean():+.1f}/day sd {x.std():.0f} up {100*(x>0).mean():.0f}% worst {x.min():.0f} total {x.sum():.0f} put {p/95:.0f}/day | weeks "+" ".join(f"{v:+.0f}" for v in x.groupby(np.arange(len(x))//7).sum()))
