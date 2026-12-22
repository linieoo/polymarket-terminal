"""The calm trader in the hourly strikes: what gap does he buy at, what does he earn, compared with everybody else at the same gap"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from hourstr import load
import re
from oos import winner,CUT
M,T=hist.load("s","btc"); G=hist.Fix("btc",CUT["btc"]); M["lo"]=[float(re.search(r"above \$?([\d,.]+?),? on",q)[1].replace(",","")) for q in M.question]; M["hi"]=np.inf; M["win"]=M.prices.map(winner); M=M[M.win.notna()&(M["T"]<=G.X.end)]; T=T[T.market.isin(M.index)]
T=T.assign(yes=(T.outcome=="Yes")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price),buy=T.side=="BUY").join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-60)&(T.ts>T["T"]-7500)]; J=hist.join(G,M[["lo","hi","T","win"]],T[["market","ts","yes","q","size","wallet","buy"]],1)
J["usd"]=J.q*J["size"]; w=J.groupby("wallet").agg(n=("usd","size"),usd=("usd","sum"),edge=("edge","mean"),free=("hret",lambda x:np.nan),q=("q","mean")).sort_values("usd",ascending=False)
def res(g): x=(g.ret-g.hret); u=g["size"]; return f"{len(g):5d} trades ${g.usd.sum():8.0f} avg gap {100*np.average(g.edge,weights=u):+.1f}c raw {100*(g.ret*u).sum()/g.usd.sum():+.1f}% free {100*((g.ret-.9*x)*u).sum()/g.usd.sum():+.1f}% price {np.average(g.q,weights=u):.2f} left {g.left.mean():.0f} min"
for k in w.index[:8]: print(k,res(J[J.wallet==k]),"buys share",round(J[J.wallet==k].buy.mean(),2))
print("all",res(J)); C=J.wallet==w.index[0]
for a,b in ((-.5,-.05),(-.05,-.02),(-.02,0),(0,.02),(.02,.04),(.04,.08),(.08,.5)):
    e=(J.edge>=a)&(J.edge<b); print(f"gap {100*a:+.0f}..{100*b:+.0f}c | calm:",res(J[C&e]) if (C&e).sum()>5 else "-"," | others:",res(J[~C&e]) if (~C&e).sum()>5 else "-")
