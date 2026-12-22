"""Do the good wallets of the first half (farwal.py) tell us something in the second half: their net buying in a market over the last 30 min / 4 h, next to our own rule?"""
import numpy as np, pandas as pd, far9, warnings; warnings.filterwarnings("ignore")
A=pd.read_pickle("far/wallets.pkl"); cut=pd.Timestamp("2026-11-25",tz="UTC").timestamp(); X=A[(A.ts<cut)&A.m3600.notna()].assign(x=lambda d:d.m3600.clip(-.15,.15)); G=X.groupby("wallet").x.agg(["mean","size","std"]); G=G[G["size"]>=40]; t=G["mean"]/(G["std"]/np.sqrt(G["size"])); good=set(G.index[t>2.5]); bad=set(G.index[t<-4]); print(len(good),"good wallets,",len(bad),"bad ones; their dollars a day in the second half:",[round(A[(A.ts>=cut)&A.wallet.isin(w)].usd.sum()/26) for w in (good,bad)])
R=[]
for (kind,c),B in A.groupby(["kind","c"]):
    B=B.sort_values("ts",kind="stable").reset_index(drop=True); f,ok=far9.fairs(B,dict(W=14400,z=1 if kind=="hit" else 0),kind); B["gap"]=np.where(ok,f-B.q-.01*B.q*(1-B.q),np.nan); B=B.sort_values(["market","ts"],kind="stable").reset_index(drop=True); m,_=pd.factorize(B.market); key=m*1e7+(B.ts.values-B.ts.min()); sg=np.where(B.yes,1,-1)*B.usd.clip(upper=500).values
    for nm,w in (("good",good),("bad",bad)):
        v=np.r_[0,np.cumsum(sg*B.wallet.isin(w).values)]
        for W in (1800,14400): lo=np.maximum(np.searchsorted(key,key-W),np.searchsorted(m,m)); hi=np.searchsorted(key,key-2,side="right"); hi=np.maximum(hi,lo); B[f"{nm}{W}"]=(v[hi]-v[lo])*np.where(B.yes,1,-1)
    R.append(B[B.ts>=cut])
P=pd.concat(R); P["ev"]=P.event; P=P[P.m3600.notna()&P.gap.notna()]; P.to_pickle("far/walsig.pkl")
def c(g,x="m3600"): 
    e=g.assign(x=g[x].clip(-.2,.2)); w=e.groupby("ev").x.agg(["sum","size"]); mu=e.x.mean(); return f"{len(g):6d} {100*mu:+5.2f}c (t {mu/(np.sqrt(((w['sum']-w['size']*mu)**2).sum())/len(e)):+4.1f})"
for lbl,Q in (("all trades",P),("our signal (2c+ under the corrected price)",P[P.gap>=.02])):
    print("==",lbl)
    for nm in ("good","bad"):
        for W in (1800,14400): v=Q[f"{nm}{W}"]; print(f"   {nm} wallets, last {W//60} min: bought the other side {c(Q[v<-20])} | nothing {c(Q[v.abs()<=20])} | bought this side {c(Q[v>20])}")
