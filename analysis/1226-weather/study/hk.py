from base import *
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["usd"]=(T.c*T["size"]).astype(float); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["r"]=T.e/T.c*T.usd
g=T[T.kind=="high"].groupby("city").agg(ev=("ev","nunique"),usd=("usd","sum"),r=("r","sum")).assign(per=lambda x:x.usd/x.ev,roi=lambda x:100*x.r/x.usd).round(1).sort_values("usd",ascending=False); print(g[["ev","per","roi"]].T.to_string())
H=T[(T.city=="hong-kong")&(T.date>=dt.date(2026,10,23))]
for kd in ("high","lowe"):
    x=H[H.kind==kd]; print(kd,"trades",len(x),"usd",round(x.usd.sum()),"wallets",x.wallet.nunique()); 
    k=x.groupby(pd.cut(x.h,[-60,-30,-18,-12,-6,0,3,6,9,12,15,18,21,24])).agg(n=("e","size"),usd=("usd","sum"),r=("r","sum")).assign(roi=lambda q:100*q.r/q.usd).round(1); print(k.T.to_string())
    w=x.groupby("wallet").agg(n=("e","size"),ev=("ev","nunique"),usd=("usd","sum"),r=("r","sum"),h=("h","median"),c=("c","median"),yes=("bet","mean")); w=w[w.ev>=10]; p=x.groupby(["wallet","ev"]).r.sum().reset_index(); q=p.groupby("wallet").r.agg(["mean","std","size"]); w["t"]=(q["mean"]/q["std"]*np.sqrt(q["size"])).reindex(w.index); w["roi"]=100*w.r/w.usd; print(w.sort_values("t",ascending=False).head(12).round(2).to_string())
