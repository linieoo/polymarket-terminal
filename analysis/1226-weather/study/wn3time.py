"""when exactly do the forecast buyers start after Google's main runs (07:45, 13:45, 19:45, 01:45 UTC)?"""
from base import *
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T=T[T.buy.astype(bool)] if "buy" in T else T; T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["m"]=((T.ts%21600)-3600*1)//300*5   # minutes since 01,07,13,19 UTC in steps of 5
for w in ("0a0c42f6b1","93dd5294fb","a3f0b63cc3","6cd2a3a016","eb1b3ef272","65f7226a82"):
    x=T[T.wallet.str.contains(w)]; g=x[(x.m>=0)&(x.m<120)]; print(w,len(x),"buys, since",x.date.min(),"| within 2 h after 01/07/13/19 UTC:",len(g)); print("   minute "+" ".join(f"{int(m):4d}" for m in range(0,120,5))); c=g.groupby("m").size(); print("   buys   "+" ".join(f"{c.get(m,0):4d}" for m in range(0,120,5)))
    e=g.groupby("m").apply(lambda y:100*(y.e/y.c*y.usd).sum()/y.usd.sum()); print("   %      "+" ".join(f"{e.get(m,np.nan):4.0f}" for m in range(0,120,5)))
