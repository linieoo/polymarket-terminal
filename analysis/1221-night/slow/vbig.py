"""Edges of 15c and more, left out of all tests so far: what would the bots have got there?"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW; import vexit
B=pd.read_pickle("B3h.pkl"); S={"noon btc Sep-Oct":pd.read_pickle("oos-n-btc.pkl")[1],"noon eth Sep-Oct":pd.read_pickle("oos-n-eth.pkl")[1],"noon Nov-Dec":B,"hourly OLD":OLD[1],"hourly NEW":NEW[1]}
for nm,A in S.items():
    l=(4,50) if "hourly" in nm else (15,175); X=A[(A.left>=l[0])&(A.left<=l[1])&(A.q>=.3)&(A.q<=.95)&(A.edge>=.15)&(A["size"]*A.q>=5)].sort_values(["market","ts"]); P=X.drop_duplicates("market"); print(f"{nm:18s} trades {len(X)} in {P.market.nunique()} markets of {A.market.nunique()}; first in each: price {P.q.mean():.2f} fair {P.f.mean():.2f} won {P.won.mean():.2f} raw {100*(P.ret/P.q).mean():+.0f}% free {100*(P.hret/P.q).mean():+.0f}%, edge max {X.edge.max():.2f}")
    if len(P)>=5: Q=vexit.sell(A,P,0.,nxt=2,minl=2.); print(" "*18,"sold at fair:",f"{100*(Q.pnl/Q.q).mean():+.0f}% raw, sold {Q.sold.mean():.2f}, hold {Q.hold.mean():.0f} min, worst {100*(Q.pnl/Q.q).min():.0f}%")
