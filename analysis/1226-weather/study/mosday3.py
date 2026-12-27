"""learned day-old forecast as rows for the money tests, only at the hours when its runs can be read.  mosday2.py [widen]"""
import sys; WID=float(sys.argv[1]) if len(sys.argv)>1 else 1.12; sys.argv=["x"]
from dayeval import *
P=pd.read_pickle("mospred2.pkl"); st_=[str(s) for s in np.load("runs.npz")["st"]]; P=P[[d>=dt.date(2026,10,20) for d in P.d]]; rows=[]
for low,H in ((1,range(-37,-13)),(0,range(-28,-4))):
    for h in H: x=P[P.low==low].copy(); x["h"]=h; rows.append(x)
D=pd.concat(rows,ignore_index=True); D["st"]=np.array(st_)[D.si.values]; D["kind"]=np.where(D.low==1,"lowe","high"); A={}
D["a"]=[A.setdefault((s,d),local_day(s,d)[0]) if (s,d) not in A else A[(s,d)] for s,d in zip(D.st,D.d)]; D["tau"]=D.a+D.h*3600; D["mu"]=D.fx+D.fix; D["sh"]=0.; D["fa"]=WID; D["M"]=np.nan; D["D"]=D.y; D.to_pickle("day_mos2.pkl")
F=pd.read_pickle("day.pkl"); F["st"]=np.array(st_)[F.si.values]; k=pd.MultiIndex.from_arrays([D.st,D.d,D.kind,D.h]); o=F.drop_duplicates(["st","d","kind","h"]).set_index(["st","d","kind","h"]); Q=D.copy(); 
for c in ("mu","sh","fa","sd"): Q[c]=o[c].reindex(k).values
Q[Q.mu.notna()].to_pickle("day_same2.pkl"); print(len(D),"rows,",Q.mu.notna().sum(),"with the old mix")
