"""Is it the wallets or the situations they buy in? One trade per market, side and 6 hours; same expiry and same side compared with each other."""
import numpy as np, pandas as pd, sys, wslow5 as w
A=w.A; G=w.flow(w.G0 if hasattr(w,"G0") else np.where(A.rt.values>1.5,1.,0),24,300); B=w.flow(np.where(A.rt.values<-1,1.,0),24,300); A["G"]=np.where(G>50,1.,np.where(G<-50,-1.,0)); A["B"]=np.where(B>50,1.,np.where(B<-50,-1.,0)); A["b6"]=(A.lefth//6).astype(int)
class R: pass
def fit(y,Z,g):
    X=np.asarray(Z,float); y=np.asarray(y,float); XI=np.linalg.pinv(X.T@X); b=XI@X.T@y; e=y-X@b; u=pd.DataFrame(X*e[:,None]).groupby(np.asarray(g)).sum().values; V=XI@(u.T@u)@XI; r=R(); r.params=dict(zip(Z.columns,b)); r.tvalues=dict(zip(Z.columns,b/np.sqrt(np.diag(V)))); return r
for lab,k in (("favourites, any edge",w.base&(A.q>=.5)&(A.edge>-.05)),("favourites, edge>=1c",w.base&(A.q>=.5)&(A.edge>=.01)),("all prices .05-.98",w.base&(A.q>=.05)&(A.edge>-.05)&(A.edge<.05))):
    P=A[k].drop_duplicates(["market","sd2","b6"]).copy(); P["y"]=100*P.hret
    X=pd.DataFrame(dict(edge=100*P.edge,G=P.G,B=P.B,q=P.q,q2=P.q**2,ll=np.log(P.lefth),betw=(P.kind=="between")*1.,eth=(P.coin=="eth")*1.),index=P.index); 
    for nm,fe in (("no groups",None),("within expiry x side",P["T"].astype(str)+P.sd2.astype(str)),("within expiry x side x 24h bucket",P["T"].astype(str)+P.sd2.astype(str)+(P.lefth//24).astype(str))):
        Y=P.y; Z=X
        if fe is not None: Y=P.y-P.y.groupby(fe).transform("mean"); Z=X-X.groupby(fe).transform("mean")
        else: Z=X.assign(const=1.)
        m=fit(Y,Z,P["T"].values); print(f"{lab} | {nm}: n {len(P)}",{c:f"{m.params[c]:+.2f} (t {m.tvalues[c]:+.1f})" for c in ("edge","G","B")})
    for h in (False,True):
        q=P[P.half==h]; fe=q["T"].astype(str)+q.sd2.astype(str); Z=X.loc[q.index]; Z=Z-Z.groupby(fe).transform("mean"); m=fit(q.y-q.y.groupby(fe).transform("mean"),Z,q["T"].values); print("     ","Dec" if h else "Nov",{c:f"{m.params[c]:+.2f} (t {m.tvalues[c]:+.1f})" for c in ("edge","G","B")})
