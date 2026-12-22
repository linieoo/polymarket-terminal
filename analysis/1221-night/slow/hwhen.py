"""Hourly windows, either side 4c sold at fair: by New York hour, by weekday, and on news days"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vsize import buys; import vexit; from multi import OLD,NEW
B=dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.9,m=.04); E=pd.read_pickle("oos-h-eth.pkl"); S={"btc old":OLD,"eth old":E,"btc new":NEW}
news={"FOMC":["2026-09-16","2026-10-28","2026-12-09"],"CPI":["2026-09-11","2026-10-14","2026-11-10","2026-12-10"],"jobs":["2026-09-04","2026-10-02","2026-11-06","2026-12-04"]}
R=[]
for nm,s in S.items():
    for i in (1,3): r=vexit.sell(s[i],buys(s[i],**B),0.,nxt=2,minl=1.); r["y"]=r.pnl/r.q; x=r.h/r.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],r.y,rcond=None)[0][1]; r["free"]=r.y-b*x; r["set"]=nm; R.append(r)
R=pd.concat(R); t=pd.to_datetime(R["T"]-3600,unit="s",utc=True).dt.tz_convert("America/New_York"); R["h"]=t.dt.hour; R["wd"]=t.dt.day_name().str[:3]; R["d"]=t.dt.strftime("%Y-%m-%d")
def line(g): w=g.groupby(["set","market"]).free.agg(["sum","size"]); m=g.free.mean(); return f"{100*m:+.1f} (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(g)):+.1f}, {len(g)//2})"
for nm in S: g=R[R.set==nm]; print(nm,"by NY hour",{int(k):f"{100*v.free.mean():+.1f}/{len(v)//2}" for k,v in g.groupby("h")})
print("all by weekday",{k:line(v) for k,v in R.groupby("wd")}); print("8 AM NY all days",line(R[R.h==8]),"9-10:",line(R[R.h.isin([9])]),"14:",line(R[R.h==14]))
for k,d in news.items(): h=14 if k=="FOMC" else 8; g=R[R.d.isin(d)&(R.h==h)]; print(k,line(g) if len(g)>5 else len(g),"| rest of those days",line(R[R.d.isin(d)&(R.h!=h)]))
