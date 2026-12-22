"""How robust is the good-wallet signal? thresholds, age and length of the flow, kinds, weeks, raw money"""
import numpy as np, pandas as pd, sys
A=pd.read_pickle("wslowA2.pkl"); A["lefth"]=(A["T"]-A.ts)/3600; A["day"]=(A["T"]//86400).astype(int); A=A.sort_values(["market","ts"],kind="stable").reset_index(drop=True)
def rate(X,md=8,mu=1000):
    D=X.groupby(["wallet","day"]).agg(h=("h","sum"),usd=("usd","sum")).reset_index(); g=D.groupby("wallet"); t=g.h.mean()/g.h.std()*g.size()**.5; ok=(g.size()>=md)&(g.usd.sum()>=mu); return t[ok]
R={h:rate(A[A.half!=h]) for h in (True,False)}; A["rt"]=np.where(A.half,A.wallet.map(R[True]),A.wallet.map(R[False])).astype(float); IX=list(A.groupby("market").indices.values()); s=np.where(A.yes,1.,-1.); TS=A.ts.values
def flow(w,H,d,cap=300):
    x=s*w*np.minimum(A.usd.values,cap); v=np.zeros(len(A))
    for ix in IX: ts=TS[ix]; c=np.r_[0,np.cumsum(x[ix])]; hi=np.searchsorted(ts,ts-d,"left"); lo=np.minimum(np.searchsorted(ts,ts-H*3600,"left"),hi); v[ix]=c[hi]-c[lo]
    return s*v
A["r"]=A.hret/A.q; A["rr"]=A.ret/A.q; A["sd2"]=A.yes.astype(int); base=(A.usd>=5)&(A.q<=.98)&(A.lefth>.25)&(A.edge<.15)
def res(P):
    if len(P)<25: return f"{len(P)}"
    e=P.r.groupby(P["T"]).sum(); a=P.half; er=P.rr.groupby(P["T"]).sum(); return f"{len(P):5d} buys q {P.q.mean():.2f} | {100*P.r.mean():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f}) Nov {100*P.r[~a].mean():+.1f} Dec {100*P.r[a].mean():+.1f} | raw {100*P.rr.mean():+.1f}% (t {er.mean()/er.std()*len(er)**.5:+.1f})"
first=lambda k:A[k].drop_duplicates(["market","sd2"])
if __name__=="__main__":
    rt=A.rt.values
    for g0 in (1.,1.5,2.,2.5):
        for b0 in (-1.,):
            G=flow(np.where(rt>g0,1.,0),6,30); B=flow(np.where(rt<b0,1.,0),6,30); k=base&(A.q>=.5)&(A.edge>=.01)&(G>50)&(B<=50); print(f"good = t>{g0} ({(R[True]>g0).sum()} / {(R[False]>g0).sum()} wallets)",res(first(k)))
    G0=np.where(rt>1.5,1.,0); B0=np.where(rt<-1,1.,0)
    for H,d in ((1,30),(6,30),(6,300),(6,1800),(24,30),(24,300),(72,300)): G=flow(G0,H,d); B=flow(B0,H,d); k=base&(A.q>=.5)&(A.edge>=.01)&(G>50)&(B<=50); print(f"flow {d}s to {H}h old",res(first(k)))
    G=flow(G0,6,300); B=flow(B0,6,300); k=base&(A.q>=.5)&(A.edge>=.01)&(G>50)&(B<=50); P=first(k); P.to_pickle("w5P.pkl")
    for g in ("kind","coin",pd.cut(P.lefth,[0,2,6,24,48,96,400]),pd.cut(P.q,[0,.6,.7,.8,.9,.95,.98]),pd.cut(P.edge,[0,.015,.02,.03,.05,.15]),pd.to_datetime(P["T"],unit="s").dt.strftime("%W"),P.yes):
        for n,x in P.groupby(g,observed=True): print("  ",n,res(x))
    P2=first(base&(A.q>=.5)&(A.edge>=.01)&(G>50)&(B<=50)&(A.rt.isna()|(A.rt<1.5))); print("bought by others than the good wallets:",res(P2))
