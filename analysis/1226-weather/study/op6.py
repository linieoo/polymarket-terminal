"""the lows' winner (6cd2a3a016): on which side of our forecast does he bet, where, when, and what happens?"""
from dayeval import *
D=load("day.pkl"); D=D[D.kind=="lowe"].reset_index(drop=True); key={(e,h):i for i,(e,h) in enumerate(zip(D.ev.values,D.h.values))}; PM=chances(D)
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); x=T[T.wallet.str.contains("6cd2a3a016")].copy(); x["e"]=(x.won-x.c-fee(x.c)).astype(float); x["usd"]=(x.c*x["size"]).astype(float); t0=meta.t0.reindex(x.ev).values; x["h"]=(x.ts.values-t0)/3600.
x["row"]=[key.get((e,int(np.floor(h))),-1) for e,h in zip(x.ev,x.h)]; print(len(x),"buys,",(x.row>=0).sum(),"with our forecast; money",round(x.usd.sum())); x["st"]=meta.st.reindex(x.ev).values
w=lambda g:pd.Series(dict(n=len(g),c=g.c.mean(),won=g.won.mean(),e=100*g.e.mean(),roi=100*(g.e/g.c*g.usd).sum()/g.usd.sum(),usd=g.usd.sum()))
x["hb"]=pd.cut(x.h,[-60,-36,-30,-24,-18,-12,-6,0,6,30]); print(x.groupby("hb",observed=True).apply(w).round(2).T.to_string()); print(x.groupby("st").apply(w).round(2).sort_values("n",ascending=False).T.to_string()); x["cb"]=pd.cut(x.c,[0,.1,.2,.35,.5,.65,.8,.9,1]); print(x.groupby(["yes","cb"],observed=True).apply(w).round(2).T.to_string())
y=x[x.row>=0].copy(); f=np.fmin(D.M,D.mu+D.sh).values[y.row.values]; act=D.D.values[y.row.values]; C=CC_=np.array([[ (a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b in zip(l,h)] for l,h in zip(LO,HI)]); c=C[y.ev.values,y.mk.values]; F_=FU[y.ev.values]; c=np.where(F_,(c-32)/1.8,c)
y["dir"]=np.where(y.yes.astype(bool),1,-1)*np.sign(c-f); y["off"]=c-f; y["miss"]=act-f; y["p"]=np.where(y.yes.astype(bool),PM[y.row.values,y.mk.values],1-PM[y.row.values,y.mk.values])
print("Yes bets: range bought less our mean, actual less our mean, corr"); g=y[y.yes.astype(bool)]; print(len(g),round(g.off.mean(),2),round(g.miss.mean(),2),round(np.corrcoef(g.off,g.miss)[0,1],2),"mean |off|",round(g.off.abs().mean(),2)); g=y[~y.yes.astype(bool)]; print("No bets",len(g),round(g.off.mean(),2),round(g.miss.mean(),2),round(np.corrcoef(g.off,g.miss)[0,1],2))
y["day"]=y.date; print("per market: how many bets",y.groupby("ev").size().describe().round(1).to_dict())
