"""what did our nine-model forecast say about the bets of the lasting winners, against price and result?"""
from dayeval import *
Dx={k:load("day.pkl") for k in ("a",)}["a"]; T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T=T[T.date>=Dx.d.min()]; T["e"]=(T.won-T.c-fee(T.c)).astype(float)
key={(e,h):i for i,(e,h) in enumerate(zip(Dx.ev.values,Dx.h.values))}; PMx=chances(Dx)
for w in ("0a0c42f6b1","93dd5294fb","a3f0b63cc3","6cd2a3a016","eb1b3ef272","65f7226a82"):
    x=T[T.wallet.str.contains(w)].copy(); t0=meta.t0.reindex(x.ev).values; x["h"]=(x.ts.values-t0)/3600.; x=x[(x.h>=-36)&(x.h<23)]; x["row"]=[key.get((e,int(np.floor(h))),-1) for e,h in zip(x.ev,x.h)]; x=x[x.row>=0]; p=PMx[x.row.values,x.mk.values]; x["p"]=np.where(x.yes.astype(bool),p,1-p); x["usd"]=(x.c*x["size"]).astype(float)
    y=(x.won-x.c).astype(float); g=(x.p-x.c); b=(g*y).sum()/(g*g).sum(); print(f"{w}: {len(x)} buys, paid {x.c.mean():.3f}, our forecast {x.p.mean():.3f}, won {x.won.mean():.3f} | slope of (won-paid) on (ours-paid) {b:+.2f} | ours says cheap (>3c): {len(x[g>.03])} buys, {100*x.e[g>.03].mean():+.1f}c; ours says dear: {len(x[g<=.03])} buys, {100*x.e[g<=.03].mean():+.1f}c")
