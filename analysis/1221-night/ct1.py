"""ComTruise in 'Bitcoin above': maker or taker, edge against our fair price, hedged result, holding time"""
import sys,io; sys.path[:0]=["/home/user/audit/slow","/tmp"]; from slowlib import zread, markets, trades; import pandas as pd,numpy as np, fair
from hedge import tab
from ab3 import px, hedge_gain, s0, X1
D="/home/user/audit/d/traders/"; M=markets(); W="0xeee92f1cc6d6e0ad0b4ffda20b01cf3678e27ecb"
d=pd.read_csv(io.StringIO(zread(D+"activity-ComTruise.csv.zst"))); d=d[(d.type=="TRADE")].copy(); d=d.join(M[["kind","coin","lo","hi","up","T","win","event"]],on="slug"); T=trades("above","btc"); k=T[T.wallet==W]; print("its above-btc rows in own list",len(d[(d.kind=="above")&(d.coin=="btc")]),"in the takers' list",len(k),"usd own",d[(d.kind=="above")&(d.coin=="btc")].usdc.sum().round(),"as taker",(k.price*k["size"]).sum().round())
# taker flag: same market, second, price, size
key=lambda x,s,t:list(zip(x[s],x[t].astype(int),x.price.round(4),x["size"].round(2))); K=set(key(k,"market","ts")); d["taker"]=[z in K for z in key(d,"slug","ts")]
a=d[(d.kind=="above")&(d.coin=="btc")&(d["T"]<s0+len(X1))].reset_index(drop=True); F=fair.Fair("BTCUSDT"); p=np.zeros(len(a)); h=np.zeros(len(a)); S=px(a.ts.values-2)
for m,ix in a.groupby("slug").indices.items(): r=a.iloc[ix[0]]; p[ix],h[ix]=hedge_gain(F,r["T"],r.lo,np.inf,a.ts.values[ix],S[ix])
a["yes"]=((a.outcome=="Yes")==(a.side=="BUY")); a["q"]=np.where(a.side=="BUY",a.price,1-a.price); a["f"]=np.where(a.yes,p,1-p); a["won"]=np.where(a.yes,a.win,1-a.win); a["fee"]=np.where(a.taker,.01*a.q*(1-a.q),0); a["edge"]=a.f-a.q-a.fee; a["ret"]=a.won-a.q-a.fee; a["hret"]=a.ret-np.where(a.yes,1,-1)*h; a["sz"]=a["size"]; a["left"]=(a["T"]-a.ts)/60
print("above-btc fills",len(a),"taker share",a.taker.mean().round(3)); print(tab(a.taker,a)); print("maker fills by our edge"); print(tab(pd.cut(a.edge[~a.taker],[-1,-.05,-.02,-.01,0,.01,.02,.05,1]),a[~a.taker])); print("maker by time left"); print(tab(pd.cut(a.left[~a.taker],[0,60,240,720,1440,2880,20000]),a[~a.taker])); print("maker by price"); print(tab(pd.cut(a.q[~a.taker],[0,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]),a[~a.taker])); print("yes/no x maker"); print(tab([a.taker,a.yes],a))
a.to_pickle("/tmp/ct_a.pkl"); g=a.sort_values("ts"); print(g[g.slug==g.slug.value_counts().index[0]][["ts","side","outcome","price","size","taker","q","f","edge"]].head(40).to_string())
