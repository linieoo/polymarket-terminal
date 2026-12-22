"""For each rule: result per buy = a + b x hedge result. a = what is left when Bitcoin's direction paid nothing (no assumption about the size of the hedge)."""
import numpy as np, pandas as pd, sys
def ab(P,nm,T="T"):
    y=(P.ret/P.q).values*100; x=((P.ret-P.hret)/P.q).values*100; X=np.c_[np.ones(len(x)),x]; XI=np.linalg.inv(X.T@X); b=XI@X.T@y; e=y-X@b; u=pd.DataFrame(X*e[:,None]).groupby(P[T].values).sum().values; se=np.sqrt(np.diag(XI@(u.T@u)@XI)); h1=(P.hret/P.q); c=h1.groupby(P[T]).sum()
    print(f"{nm:46s} {len(P):5d} buys | raw {y.mean():+.1f}% | hedge slope {b[1]:.2f} (se {se[1]:.2f}) | left: {b[0]:+.1f}% (t {b[0]/se[0]:+.1f}); with slope 1: {100*h1.mean():+.1f}% (t {c.mean()/c.std()*len(c)**.5:+.1f}); with .86: {(y-.864*x).mean():+.1f}%"); return b,se
if __name__=="__main__":
    import wslow5b as w
    A=pd.read_pickle("wslowA2.pkl"); Z=w.A; Z["hret"]=Z.ret-Z.hp   # slope 1 again
    G=w.flow(np.where(Z.rt.values>1.5,1.,0),24,300); B=w.flow(np.where(Z.rt.values<-1,1.,0),24,300); f=lambda c:Z[w.base&(Z.q>=.5)&c].drop_duplicates(["market","sd2"])
    for m in (0,.01,.02):
        ab(f((Z.edge>=m)&(G>50)&(B<=50)),f"good bought, bad not, edge>={m}"); ab(f((Z.edge>=m)&(G>50)&(B<=50)&Z.half),"   December"); ab(f((Z.edge>=m)&(G>50)&(B<=50)&~Z.half),"   November"); ab(f((Z.edge>=m)),f"all, edge>={m}")
    for y in (True,False): ab(f((Z.edge>=.01)&(G>50)&(B<=50)&(Z.yes==y)),f"   good, edge>=.01, {'Yes' if y else 'No'}")
    B3=pd.read_pickle("B3h.pkl"); B3["lm"]=(B3["T"]-B3.ts)/60; v=B3[(B3.edge>=.02)&(B3.edge<.15)&(B3.q>=.6)&(B3.q<=.98)&(B3.lm>=15)&(B3.lm<=120)&(B3["size"]*B3.q>=5)].sort_values(["market","ts"]).drop_duplicates("market"); ab(v,"v4 rule")
    M=pd.read_pickle("/home/user/audit/hr/M5.pkl"); print(list(M.columns))
