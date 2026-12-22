"""Good and bad wallets' recent buys as a signal next to our own edge. Wallets rated on the other half; one row per trade by anybody (price really paid), results direction-free."""
import numpy as np, pandas as pd
A=pd.read_pickle("wslowA.pkl"); A["lefth"]=(A["T"]-A.ts)/3600; A["day"]=(A["T"]//86400).astype(int)
def rate(X):
    D=X.groupby(["wallet","day"]).agg(h=("h","sum"),usd=("usd","sum")).reset_index(); g=D.groupby("wallet"); t=g.h.mean()/g.h.std()*g.size()**.5; ok=(g.size()>=8)&(g.usd.sum()>=1000); return t[ok]
out=[]
for test in (True,False):
    r=rate(A[A.half!=test]); D=A[(A.half==test)&(A.lefth>.25)].sort_values(["market","ts"],kind="stable").reset_index(drop=True); D["rt"]=D.wallet.map(r); D["g"]=np.where(D.rt>1.5,1.,0.)*np.minimum(D.usd,300); D["b"]=np.where(D.rt<-1,1.,0.)*np.minimum(D.usd,300); s=np.where(D.yes,1.,-1.)
    for nm in ("g","b"):
        for H in (1,6):
            v=np.zeros(len(D)); 
            for mk,ix in D.groupby("market").indices.items():
                ts=D.ts.values[ix]; x=(s*D[nm].values)[ix]; c=np.r_[0,np.cumsum(x)]; hi=np.searchsorted(ts,ts-30,"left"); lo=np.searchsorted(ts,ts-H*3600,"left"); v[ix]=c[hi]-c[np.minimum(lo,hi)]   # flow older than 30 s, within H hours
            D[f"{nm}{H}"]=s*v   # positive: the same side as this trade
    out.append(D)
D=pd.concat(out,ignore_index=True); D.to_pickle("wslow4.pkl"); D["r"]=D.hret/D.q
def res(P):
    if len(P)<25: return f"{len(P)}"
    e=P.r.groupby(P["T"]).sum(); a=P.half; return f"{len(P):5d} buys q {P.q.mean():.2f} | {100*P.r.mean():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f}) Nov {100*P.r[~a].mean():+.1f} Dec {100*P.r[a].mean():+.1f}"
D["sd2"]=D.yes.astype(int); base=(D.usd>=5)&(D.q<=.98)
for lab,q0 in (("favourites .5-.98",.5),(".1-.98",.1)):
    print("==",lab)
    for m in (-.005,.005,.01,.02,.03):
        k=base&(D.q>=q0)&(D.edge>=m)&(D.edge<.15)
        for nm,c in (("all",True),("good bought it (6h)",D.g6>50),("good bought it (1h)",D.g1>50),("no good flow",D.g6.abs()<=50),("good sold it",D.g6<-50),("bad bought it",D.b6>50),("bad sold it",D.b6<-50),("good bought, bad not",(D.g6>50)&(D.b6<=50)),("good minus bad >100",(D.g6-D.b6)>100)):
            print(f"edge>={m} {nm:22s}",res(D[k&c].drop_duplicates(["market","sd2"])))
