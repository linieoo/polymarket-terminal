"""Same with Bitcoin's price to the second (no stale-minute artefact)."""
import sys; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd, fair, time
from hedge import tab
Z=np.load("/home/user/audit/d/b90.npz"); s0=int(Z["s0"]); X1=Z["x"]
def px(t): return X1[np.clip(np.asarray(t).astype(np.int64)-s0,0,len(X1)-1)]
def hedge_gain(F,T,lo,hi,t,S):
    """from second t (price S) to the end, 1 share of Yes, minute rebalancing on the model's delta"""
    n0=int((t.min()-F.t0)//60)+1; n1=int((T-F.t0)//60); i=np.arange(n0,n1); tm=F.t0+i*60.; Sm=px(tm-1); e=2e-4; Tn=np.full(len(i),T)
    P=lambda tt,SS,TT:F.above(tt,TT,lo,SS)-(F.above(tt,TT,hi,SS) if np.isfinite(hi) else 0.) if lo>0 else 1.-F.above(tt,TT,hi,SS)
    d=(P(tm,Sm*(1+e),Tn)-P(tm,Sm*(1-e),Tn))/(2*e*Sm); S1=np.r_[Sm[1:],px(T-1)]; g=np.r_[np.cumsum((d*(S1-Sm))[::-1])[::-1],0.]
    k=np.clip(((t-F.t0)//60).astype(int)+1-n0,0,len(g)-1); Tt=np.full(len(t),T); p=P(t,S,Tt); d0=(P(t,S*(1+e),Tt)-P(t,S*(1-e),Tt))/(2*e*S); nxt=np.where(k<len(Sm),Sm[np.minimum(k,len(Sm)-1)] if len(Sm) else px(T-1),px(T-1)); return p,d0*(nxt-S)+g[k]
if __name__=="__main__":
    F=fair.Fair("BTCUSDT"); B=pd.read_pickle("ab_T.pkl"); B=B[(B["T"]<s0+len(X1))&(B.ts>s0+60)].reset_index(drop=True); E=[-1,-.2,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,.2,1]
    for dl in (0,3,10):
        p=np.zeros(len(B)); h=np.zeros(len(B)); S=px(B.ts.values-dl)
        for m,ix in B.groupby("market").indices.items(): r=B.iloc[ix[0]]; p[ix],h[ix]=hedge_gain(F,r["T"],r.lo,np.inf,B.ts.values[ix],S[ix])
        sg=np.where(B.yes,1,-1); B["f"]=np.where(B.yes,p,1-p); B["edge"]=B.f-B.q-B.feec; B["hret"]=B.ret-sg*h; print("price",dl,"s before the trade's time stamp; sd hedged",B.hret.std().round(3)); print(tab(pd.cut(B.edge,E),B))
        if dl==3: B.to_pickle("ab_T3.pkl")
