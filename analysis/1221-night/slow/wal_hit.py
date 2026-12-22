"""The two hit-market specialists: hedged result of every trade by price, time left, side and our edge."""
import sys,io,time; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, slowlib as s, slowall, fair; from hedge import tab
D="/home/user/audit/d/traders/"; F={c:fair.Fair(slowall.SY[c]) for c in("btc","eth")}; X={c:slowall.Spot(c) for c in("btc","eth")}; M=s.markets(); orig=s.trades
for nm in ("x6916Cc00AA1c3e75ECf4081DF7caE7D2f3592fd","ComTruise"):
    d=pd.read_csv(io.StringIO(s.zread(D+f"activity-{nm}.csv.zst"))); d=d[d.type=="TRADE"].rename(columns={"slug":"market"})[["market","ts","outcome","side","price","size"]]; d=d.join(M[["kind","coin"]],on="market"); out=[]
    for c in ("btc","eth"):
        q=d[(d.kind=="hit")&(d.coin==c)].drop(columns=["kind","coin"]).astype({"price":float,"size":float}); s.trades=lambda k,cc,q=q:q; T=slowall.join("hit",c,F[c],X[c],cap=1e9); out.append(T)
    T=pd.concat(out); T["ret"]+=T.feec; T["hret"]+=T.feec; T["edge"]+=T.feec   # mostly maker: no fee
    T.to_pickle(f"/home/user/audit/slow/W-{nm[:5]}.pkl"); print("\n==",nm[:9],"hit fills",len(T),"days",round((T.ts.max()-T.ts.min())/86400)); print(tab(T.coin,T)); print(tab(pd.cut(T.edge,[-1,-.1,-.05,-.03,-.01,0,.01,.03,.05,.1,1]),T)); print(tab(pd.cut(T.q,[0,.02,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]),T)); print(tab(pd.cut(T.left,[0,60,240,1440,4320,10080,50000]),T)); print(tab([T.up==1,T.yes],T))
