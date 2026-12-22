import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import port
for per in ("old","new"):
    S,days=port.sets(per)
    for cap in (20.,50.):
        X=pd.concat([pd.DataFrame(dict(a=r.ts,b=r.ts+r.hold*60,u=np.minimum(r.avail,cap))) for r in S.values()]); e=pd.concat([pd.Series(X.u.values,index=X.a.values),pd.Series(-X.u.values,index=X.b.values)]).sort_index(); o=e.cumsum(); print(per,f"${cap:.0f} a buy: money in open positions, average ${np.average(o.values[:-1],weights=np.diff(o.index.values)):.0f}, 95% of the time under ${np.quantile(np.repeat(o.values[:-1],np.maximum((np.diff(o.index.values)//60).astype(int),0)),.95):.0f}, most ever ${o.max():.0f}")
