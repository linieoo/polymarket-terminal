"""All slower markets, one $20 order a side: which gap, which prices, how many minutes? One change at a time; cautious timing with a price 1 s old, and first in line with a price 3 s old"""
import sys, os, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import noonseq as s
rd=lambda f:pd.read_pickle(f); U=lambda x:pd.Timestamp(x).timestamp(); mode=sys.argv[1]; g=lambda f,i:rd(f)[i]; hc=pickle.load(open("hc.pkl","rb"))
W=dict(lo=4.,hi=50.,q0=.3,q1=.9,gap_buy=300.,sell_until=1.); F4=dict(lo=8.,hi=180.,q0=.3,q1=.9,gap_buy=300.,sell_until=2.); K=dict(lo=4.,hi=110.,q0=.3,q1=.95,gap_buy=300.,sell_until=1.); j,k=(3,1) if mode=="signal" else (1,0)
L=[("1h","btc",g("oos-h-btc.pkl",j),W),("1h","btc",hc[j],W),("1h","eth",g("oos-h-eth.pkl",j),W),("1h","eth",rd("w4-1h-eth.pkl"),W),("1h","sol",g("win-h-sol.pkl",k),W),("1h","sol",g("win-u-sol.pkl",k),W),("1h","xrp",g("win-h-xrp.pkl",k),W),("4h","btc",g("win-f-btc.pkl",k),F4),("strikes","btc",g("hs-btc.pkl",j),K),("strikes","eth",g("hs-eth.pkl",j),K)]
D=[]
for kind,c,A,kw in L:
    A=A[(A.ts>=U("2026-09-17"))&(A.ts<U("2026-12-21"))].copy()
    if not len(A): continue
    A["coin"]=c; A["H"]=A.ret-A.hret; A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); D.append((kind,c,A.sort_values("ts",kind="stable").reset_index(drop=True),kw))
def tot(nm,**more):
    o=[];U_=0
    for kind,c,A,kw in D:
        k2={**kw,**{a:b for a,b in more.items() if not a.startswith("x")}}
        if "xhi" in more: k2["hi"]=kw["hi"]*more["xhi"]
        if "xlo" in more: k2["lo"]=kw["lo"]*more["xlo"]
        R,n,u,h=s.run(A,coins=(c,),cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,**{**dict(y_take=0.,usd=20.,side_cap=1.,late=2. if mode=="late" else 0.),**k2}); R.attrs={}; R["d"]=pd.to_datetime(R.index,unit="s").floor("D"); R["kind"]=kind; o.append(R); U_+=u[0]
    P=pd.concat(o); d=P.groupby("d").raw.sum().reindex(pd.date_range("2026-09-17","2026-12-20"),fill_value=0.); f=(P.raw-.9*P.h).groupby(P.d).sum().reindex(d.index,fill_value=0.); n=d["2026-11-18":]; f2=f["2026-11-18":]; print(f"{nm:34s} ${U_/95:5.0f}/day raw {d.mean():+6.1f} sd {d.std():3.0f} up {100*(d>0).mean():3.0f}% worst {d.min():5.0f} free {f.mean():+6.1f} = {100*f.sum()/U_:+.1f}% | since 18 Nov raw {n.mean():+6.1f} up {100*(n>0).mean():3.0f}% worst {n.min():5.0f} free {f2.mean():+6.1f} (t {f2.mean()/f2.std()*len(f2)**.5:.1f})",flush=True)
for nm,k in (("as v17 (4c, sold at the fair price)",{}),("3c",dict(m_buy=.03)),("5c",dict(m_buy=.05)),("6c",dict(m_buy=.06)),("8c",dict(m_buy=.08)),("sold 1c over the fair price",dict(y_take=.01)),("sold 2c over",dict(y_take=.02)),("sold already 1c under",dict(y_take=-.01)),("sold already 2c under",dict(y_take=-.02)),("held",dict(y_take=1.)),("from 15c",dict(q0=.15)),("to 97c",dict(q1=.97)),("only 50c+",dict(q0=.5)),("only under 50c",dict(q1=.5)),("two orders a side",dict(side_cap=2.)),("until half as near the end",dict(xlo=2.)),("only the last half of the time",dict(xhi=.5))): tot(nm,**k)
