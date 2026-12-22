"""How much money do takers spend at the prices our rules want? (upper limit for the bots, per day)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW
def c(A,l0,l1,q0,q1,m,nm):
    X=A[(A.left>=l0)&(A.left<=l1)&(A.q>=q0)&(A.q<=q1)&(A.edge>=m)&(A.edge<.15)]; d=(A["T"].max()-A["T"].min())/86400+1; usd=X.q*X["size"]; mk=usd.groupby([X.market,X.ts//600]).sum(); free=100*np.average((X.hret/X.q).clip(-3,5),weights=usd)
    print(f"{nm:34s} ${usd.sum()/d:8.0f} a day, {len(X)/d:5.0f} trades a day, median trade ${usd.median():.0f}, median per market and 10 min ${mk.median():.0f}, weighted by money {free:+.1f}%")
B=pd.read_pickle("B3h.pkl")
for p,S in (("Sep-Oct",{x:pd.read_pickle(f"oos-n-{x}.pkl")[1] for x in ("btc","eth")}),("Nov-Dec",{x:B[B.coin==x] for x in ("btc","eth")}),("Nov-Dec",{"sol":pd.read_pickle("oos-n-sol.pkl")[1]})):
    for x,A in S.items(): c(A,15,175,.3,.95,.04,f"noon v5 {x} {p}")
c(OLD[1],4,50,.3,.9,.05,"hourly h8 btc Sep-Nov"); c(NEW[1],4,50,.3,.9,.05,"hourly h8 btc Nov-Dec"); c(NEW[1],4,50,.5,.98,.03,"hourly h7 btc Nov-Dec")
for f,l in (("w4-1h-eth",(4,50)),("w4-4h-btc",(8,180))): A=pd.read_pickle(f+".pkl"); A["T"]=A["T"].astype(int); c(A,*l,.3,.9,.04,f"{f} 4c")
