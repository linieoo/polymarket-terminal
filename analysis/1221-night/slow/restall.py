"""Resting bids M cents under our fair price on both sides of every slower market, always better than or equal to what the taker hit: what would they have earned? Held to the end, no fee for makers.
Our price is 1 or 3 s old when the order rests there. At most $20 a fill, one fill a minute per side, 10 a market."""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vsize import buys
rd=pd.read_pickle; hc=pickle.load(open("hc.pkl","rb")); g=lambda f,i:rd(f)[i]
S={"BTC strikes":[(1,g("hs-btc.pkl",1)),(3,g("hs-btc.pkl",3))],"ETH strikes":[(1,g("hs-eth.pkl",1)),(3,g("hs-eth.pkl",3))],"noon Sep-Oct BTC":[(3,g("oos-n-btc.pkl",3))],"noon Sep-Oct ETH":[(3,g("oos-n-eth.pkl",3))],"noon Nov-Dec":[(2,rd("B3h.pkl"))],"BTC hourly new":[(1,hc[1]),(3,hc[3])],"ETH hourly new":[(3,rd("w4-1h-eth.pkl"))],"SOL hourly new":[(1,g("win-u-sol.pkl",0)),(3,g("win-u-sol.pkl",1))],"BTC 4h old":[(3,g("win-f-btc.pkl",1))],"BTC 4h new":[(3,rd("w4-4h-btc.pkl"))],"ETH daily":[(3,g("win-d-eth.pkl",1))],"SOL 15m":[(1,g("w15b-sol.pkl",0))],"XRP 15m":[(1,g("w15b-xrp.pkl",0))]}
for nm,L in S.items():
    for age,A in L:
        o=[]; days=(A["T"].max()-A["T"].min())/86400
        for m in (.03,.05,.07,.10):
            B=np.floor((1-A.f-m)*100+1e-9)/100; F=pd.DataFrame(dict(market=A.market,T=A["T"],ts=A.ts,yes=~A.yes.astype(bool),q=B,size=A["size"],left=A.left,f=1-A.f,won=1-A.won,h=-(A.ret-A.hret))); F=F[(1-A.q<=B+1e-9)&(B>=.05)&(B<=.93)&(A.left>=2)]; F["edge"]=1.; F["mk"]=F.market.astype(str)+F.yes.astype(str); F["ret"]=F.won-F.q
            X=F.assign(market=F.mk); P=buys(X.assign(edge=.2),gap=60,nmax=10,l0=2,l1=1e9,q0=.05,q1=.93,m=.1)
            if len(P)<30: o.append(f"{100*m:.0f}c few"); continue
            y=P.ret-.9*P.h; u=np.minimum(P["size"]*P.q,20)/P.q; w=(y*u).groupby(P["T"]).sum(); o.append(f"{100*m:.0f}c: {100*(y*u).sum()/u.sum():+.1f}c a share (t {w.mean()/w.std()*len(w)**.5:+.1f}), {len(P)/days:.0f} fills, ${(y*u).sum()/days:+.0f}/day")
        print(f"{nm:18s} {age} s old | "+" | ".join(o),flush=True)
