"""the learned forecast (mospred.pkl, day-old runs) against the market in the evening before: scores, weights, money.  moseval.py"""
import sys; sys.argv=["x"]
from dayeval import *
P=pd.read_pickle("mospred.pkl"); st_=[str(s) for s in np.load("runs.npz")["st"]]; rows=[]
for h in (-18,-12,-6,-1):
    x=P.copy(); x["h"]=h; rows.append(x)
D=pd.concat(rows,ignore_index=True); D["st"]=np.array(st_)[D.si.values]; D["kind"]=np.where(D.low==1,"lowe","high"); a={}
D["a"]=[a.setdefault((s,d),local_day(s,d)[0]) for s,d in zip(D.st,D.d)]; D["tau"]=D.a+D.h*3600; D["mu"]=D.fx+D.fix; D["sh"]=0.; D["fa"]=1.; D["M"]=np.nan; D["D"]=D.y; D.to_pickle("day_mos.pkl"); Dp=D.copy(); Dp["mu"]=Dp.fx+Dp.e12; Dp.to_pickle("day_plain.pkl"); print(len(D))
