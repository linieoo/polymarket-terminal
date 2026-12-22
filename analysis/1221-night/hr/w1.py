"""Who earns in hourly and 4-hour BTC/ETH windows (taker trades held to the end), and does it repeat in the other half of the days?"""
import sys; sys.path.insert(0,"/home/user/audit/hr"); import numpy as np, pandas as pd, hr2
M=hr2.markets().dropna(subset=["k","final"]); M["K"]=M.k.astype(float); M["F"]=M.final.astype(float); A=[]
for kind in ("1h","4h","1d"):
    for coin in ("btc","eth"):
        m=M[(M.kind==kind)&(M.coin==coin)].drop_duplicates("start").set_index("start"); m["up"]=m.F>=m.K; T=pd.read_csv(hr2.rd(hr2.D+f"updown-{kind}-{coin}.csv.zst"),dtype={"wallet":str}); T=T.join(m[["step","up"]],on="start").dropna(subset=["up"]); T["kind"]=kind; T["coin"]=coin; A.append(T)
T=pd.concat(A); T["left"]=T.start+T.step-T.ts; T=T[T.left>0]; T["bup"]=(T.outcome=="Up")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price); T["won"]=(T.bup==T.up.astype(bool)).astype(float); T["pnl"]=(T.won-T.q-.01*T.q*(1-T.q))*T["size"]; T["usd"]=T.q*T["size"]; T.to_pickle("W.pkl")
mid=T.start.median(); T["h"]=(T.start>mid).astype(int)
print("takers together:",T.groupby(["kind","coin"]).agg(trades=("usd","size"),usd=("usd","sum"),pnl=("pnl","sum"),wallets=("wallet","nunique")).assign(pct=lambda d:100*d.pnl/d.usd).round(2))
g=T.groupby("wallet").agg(n=("usd","size"),mk=("start","nunique"),usd=("usd","sum"),pnl=("pnl","sum"),q=("q","mean"),left=("left","median"),kinds=("kind",lambda s:"/".join(sorted(set(s)))),coin=("coin",lambda s:"/".join(sorted(set(s))))); w=T.groupby(["wallet","start","kind","coin"]).pnl.sum().reset_index(); s=w.groupby("wallet").pnl.agg(["mean","std","size"]); g["t"]=s["mean"]/s["std"]*s["size"]**.5
h=T.groupby(["wallet","h"]).agg(p=("pnl","sum"),u=("usd","sum")).unstack(fill_value=0); g["p0"]=h["p"][0]; g["p1"]=h["p"][1]; g["u0"]=h["u"][0]; g["u1"]=h["u"][1]
b=g[(g.mk>=40)&(g.u0>500)&(g.u1>500)]; r0,r1=b.p0/b.u0,b.p1/b.u1; print(len(b),"wallets with 40+ windows in both halves; rank correlation of return between halves",r0.rank().corr(r1.rank()).round(3)); print(b.sort_values("t",ascending=False).head(18).round(3).to_string())
top=b[(b.p0>0)&(r0>0.01)]; print("winners of half 1:",len(top),"-> half 2:",round(top.p1.sum()),"on",round(top.u1.sum()),"=%.2f%%"%(100*top.p1.sum()/top.u1.sum()),"| others",round(b.drop(top.index).p1.sum()),"%.2f%%"%(100*b.drop(top.index).p1.sum()/b.drop(top.index).u1.sum()))
