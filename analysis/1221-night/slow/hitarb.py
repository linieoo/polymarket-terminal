"""Riskless pairs among "hit" markets: same level and direction, one window inside the other (P_outer >= P_inner). Cheap outer Yes + cheap inner No bought by takers within W s of each other.
hitarb.py -> how often, how many dollars"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowlib as s, warnings; warnings.filterwarnings("ignore")
M=s.markets(); 
for c in ("btc","eth"):
    A=pd.read_pickle(f"far/hit-{c}-d.pkl"); A["yes"]=A.yes.astype(bool); m=M.loc[A.market.unique()]; m=m[["lo","up","t0","T","event"]]; G={k:g.sort_values("ts") for k,g in A.groupby("market")}; pairs=[]
    for (lo,up),g in m.groupby(["lo","up"]):
        g=g.sort_values("T"); ix=list(g.index)
        for a in ix:
            for b in ix:
                if a!=b and g["T"][a]>=g["T"][b]-1 and g.t0[a]<=max(g.t0[b],0)+1: pairs.append((a,b))
    R=[]
    for a,b in pairs:
        x=G[a][G[a].yes]; y=G[b][~G[b].yes]      # outer Yes, inner No, each as a taker paid
        if not len(x) or not len(y): continue
        i=np.searchsorted(y.ts.values,x.ts.values-30); 
        for t,q,z,k in zip(x.ts.values,x.q.values,x["size"].values,i):
            while k<len(y) and y.ts.values[k]<=t+30:
                q2=y.q.values[k]; cost=q+q2+.01*q*(1-q)+.01*q2*(1-q2)
                if cost<.995: R.append((a,b,t,q,q2,1-cost,min(z,y["size"].values[k])))
                k+=1
    R=pd.DataFrame(R,columns=["outer","inner","t","q","q2","gain","n"]); print(c,len(pairs),"pairs of markets,",len(R),"pairs of trades under 99.5c")
    if len(R):
        R["mi"]=R.t//60; Z=R.sort_values("gain",ascending=False).groupby(["outer","inner","mi"]).first().reset_index(); Z["usd"]=Z.gain*Z.n; print("  minutes with one:",len(Z),"| gain a share, median",round(100*Z.gain.median(),1),"c | dollars in all",round(Z.usd.sum()),"over 51 days, of them from pairs 2c+",round(Z.usd[Z.gain>=.02].sum())); print(Z.sort_values("usd",ascending=False).head(6)[["outer","inner","q","q2","gain","n","usd"]].to_string(index=False,max_colwidth=60)); print("  by day:",Z.groupby((Z.t//86400)).usd.sum().describe()[["count","mean","50%","max"]].round(1).to_dict())
