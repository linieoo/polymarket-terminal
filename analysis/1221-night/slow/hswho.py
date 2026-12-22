"""Who takes in the hourly strikes, and who knows something we don't?  hswho.py"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import re, numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from oos import CUT,winner
O=[]
for coin in ("btc","eth"):
    M,T=hist.load("s",coin); G=hist.Fix(coin,CUT[coin]); M["lo"]=[float((re.search(r"above \$?([\d,.]+?),? on",q or "") or [0,"nan"])[1].replace(",","")) for q in M.question]; M["hi"]=np.inf; M["win"]=M.prices.map(winner); ok=M.lo.notna()&M.win.notna()&(M["T"]<=G.X.end)&(M["T"]>G.X.s0+20000); M=M[ok].copy(); M["T"]=M["T"].astype(int); T=T[T.market.isin(M.index)]; T=T.assign(yes=(T.outcome=="Yes")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-60)&(T.ts>T["T"]-7500)]; J=hist.join(G,M[["lo","hi","T","win"]],T[["market","ts","yes","q","size","wallet","side"]],1); J["coin"]=coin; O.append(J)
J=pd.concat(O); J["usd"]=J.q*J["size"]; J["y"]=(J.ret-.9*(J.ret-J.hret))*J["size"]; J["raw"]=J.ret*J["size"]; J["exp"]=J.edge*J["size"]; J["unex"]=J.y-J.exp; J["day"]=J.ts//86400; J.to_pickle("hswho.pkl")
print("all takers: $",round(J.usd.sum()),"earned (direction out)",round(J.y.sum()),"wallets",J.wallet.nunique())
def tab(g):
    e=g.groupby("T").y.sum(); u=g.groupby("T").unex.sum(); return pd.Series(dict(n=len(g),usd=g.usd.sum(),days=g.day.nunique(),events=len(e),free=e.sum(),t=e.mean()/e.std()*len(e)**.5 if len(e)>2 else 0,raw=g.raw.sum(),gap=100*(g.edge*g["size"]).sum()/g["size"].sum(),unexp=u.sum(),tu=u.mean()/u.std()*len(u)**.5 if len(u)>2 else 0,price=(g.q*g["size"]).sum()/g["size"].sum(),left=np.average(g.left,weights=g["size"]),sells=(g.side=="SELL").mean()))
W=J.groupby("wallet").apply(tab); W=W[(W.usd>1500)&(W.events>=15)]; print(len(W),"wallets with $1500+ and 15+ hours"); pd.set_option("display.width",220); 
print(W.sort_values("free",ascending=False).head(14).round(2).rename(index=lambda x:x[:10]).to_string()); print("worst"); print(W.sort_values("free").head(8).round(2).rename(index=lambda x:x[:10]).to_string()); print("know more than our price"); print(W.sort_values("tu",ascending=False).head(8).round(2).rename(index=lambda x:x[:10]).to_string())
