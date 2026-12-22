"""All slow and hourly rules together, day by day: stake at most CAP dollars and never more than the real taker got; prices 2-3 s old; sold at fair.   port.py [cap ...]"""
import sys, os; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings("ignore")
from vsize import buys; import vexit
rd=lambda f:pd.read_pickle(f)
def trades(A,minl,**k):
    P=buys(A,**k); r=vexit.sell(A,P,0.,nxt=2,minl=minl); r["avail"]=(P["size"]*P.q).values; r["edge"]=P.edge.values; return r
H=dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.9,m=.04); H4=H; N=dict(q0=.3,q1=.95,m=.04,gap=600,nmax=5,l0=15,l1=175); F=dict(gap=300,nmax=5,l0=8,l1=180,q0=.3,q1=.9,m=.04); K=dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.04)
def sets(period):
    if period=="new":
        hc=pickle.load(open("hc.pkl","rb")); o={"hourly BTC":trades(hc[3],1.,**H),"hourly ETH":trades(rd("w4-1h-eth.pkl"),1.,**H4),"noon BTC+ETH":trades(rd("B3h.pkl"),2.,**N),"noon SOL":trades(rd("oos-n-sol.pkl")[3],2.,**N),"4-hour BTC":trades(rd("w4-4h-btc.pkl"),2.,**F),"hourly SOL":trades(rd("win-u-sol.pkl")[1],1.,**H4)}
        for c in ("btc","eth"):
            if os.path.exists(f"hs-{c}.pkl"): o["strikes "+c.upper()]=trades(rd(f"hs-{c}.pkl")[3],1.,**K)
        a,b=pd.Timestamp("2026-11-18").timestamp(),pd.Timestamp("2026-12-21").timestamp()
    else:
        o={"hourly BTC":trades(rd("oos-h-btc.pkl")[3],1.,**H),"hourly ETH":trades(rd("oos-h-eth.pkl")[3],1.,**H4),"noon BTC":trades(rd("oos-n-btc.pkl")[3],2.,**N),"noon ETH":trades(rd("oos-n-eth.pkl")[3],2.,**N),"4-hour BTC":trades(rd("win-f-btc.pkl")[1],2.,**F),"hourly SOL (Oct)":trades(rd("win-h-sol.pkl")[1],1.,**H4),"hourly XRP (Oct)":trades(rd("win-h-xrp.pkl")[1],1.,**H4)}; a,b=pd.Timestamp("2026-09-17").timestamp(),pd.Timestamp("2026-11-01").timestamp()
    return {k:v[(v.ts>=a)&(v.ts<b)] for k,v in o.items()},(b-a)/86400
if __name__=="__main__":
    caps=[float(x) for x in sys.argv[1:]] or [20.,50.]
    for per in ("old","new"):
        S,days=sets(per)
        for cap in caps:
            al=[]; print(f"== {per}: {days:.0f} days, up to ${cap:.0f} a buy, never more than the real taker got")
            for nm,r in S.items():
                u=np.minimum(r.avail,cap); x=r.h/r.q; y=r.pnl/r.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; g=pd.DataFrame(dict(d=r.ts//86400,p=u*y,f=u*(y-b*x),u=u,nm=nm)); al.append(g); D=g.groupby("d").p.sum(); print(f"  {nm:14s} {len(r)/days:5.1f} buys a day, ${u.sum()/days:5.0f} a day, earns ${g.f.sum()/days:+6.1f} direction-free ({100*g.f.sum()/u.sum():+.1f}%), ${g.p.sum()/days:+6.1f} raw; $ at all sizes {r.avail.sum()/days:.0f}")
            A=pd.concat(al); D=A.groupby("d").p.sum().reindex(range(int(A.d.min()),int(A.d.max())+1),fill_value=0.); Fz=A.groupby("d").f.sum(); print(f"  ALL            ${A.u.sum()/days:5.0f} a day, direction-free ${A.f.sum()/days:+.0f}, raw ${D.mean():+.0f} a day, sd {D.std():.0f}, days up {100*(D>0).mean():.0f}%, worst {D.min():.0f}, best {D.max():.0f}, deepest fall {(D.cumsum()-D.cumsum().cummax()).min():.0f}")
