import numpy as np, pandas as pd, io, contextlib
A=pd.read_pickle("smile.pkl"); A["lefth"]=(A["T"]-A.ts)/3600
if "day" not in A: A["day"]=(A["T"]//86400).astype(int)
A["sd2"]=A.yes.astype(int); A["b6"]=(A.lefth//6).astype(int); A["r"]=A.hret/A.q; A["rr"]=A.ret/A.q
B=A[A.fsy.notna()&(A.q>.03)&(A.q<.98)&(A.lefth>.5)&(A.usd>=5)].copy(); ll=lambda p,y:-(y*np.log(np.clip(p,.003,.997))+(1-y)*np.log(np.clip(1-p,.003,.997)))
P=B.drop_duplicates(["market","sd2","b6"])
for nm,x in [("all trades",B),("one per market, side, 6 h",P),("Nov",P[~P.half]),("Dec",P[P.half]),("above",P[P.kind=="above"]),("between",P[P.kind=="between"])]: print(f"{nm:26s} {len(x):6d} log loss: ours {ll(x.f,x.won).mean():.4f} neighbours {ll(x.fsy,x.won).mean():.4f} price {ll(x.q,x.won).mean():.4f} half-half {ll((x.f+x.fsy)/2,x.won).mean():.4f} | sd from price: ours {(x.f-x.q).std():.3f} neighbours {(x.fsy-x.q).std():.3f}")
def fit(y,Z,g):
    X=np.asarray(Z,float); y=np.asarray(y,float); XI=np.linalg.pinv(X.T@X); b=XI@X.T@y; e=y-X@b; u=pd.DataFrame(X*e[:,None]).groupby(np.asarray(g)).sum().values; V=XI@(u.T@u)@XI; return {c:f"{v:+.2f} (t {v/s:+.1f})" for c,v,s in zip(Z.columns,b,np.sqrt(np.diag(V)))}
P=P[(P.edges.abs()<.12)&(P.edge.abs()<.12)]
for nm,x in [("all",P),("Nov",P[~P.half]),("Dec",P[P.half]),("above",P[P.kind=="above"]),("between",P[P.kind=="between"]),("favourites",P[P.q>=.5])]: print(nm,len(x),"cents won per cent of edge:",fit(100*x.hret,pd.DataFrame(dict(ours=100*x.edge,neighbours=100*x.edges,const=1.)),x["T"]))
def res(P):
    if len(P)<25: return f"{len(P)}"
    e=P.r.groupby(P["T"]).sum(); a=P.half; er=P.rr.groupby(P["T"]).sum(); return f"{len(P):5d} buys q {P.q.mean():.2f} | {100*P.r.mean():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f}) Nov {100*P.r[~a].mean():+.1f} Dec {100*P.r[a].mean():+.1f} | raw {100*P.rr.mean():+.1f}% (t {er.mean()/er.std()*len(er)**.5:+.1f})"
for q0,q1 in ((.5,.98),(.1,.5)):
    for m1,m2 in ((-1,.01),(-1,.02),(-1,.03),(0,.02),(.01,.01),(.02,.01),(.02,.02),(.02,-1),(.03,-1)):
        k=(B.q>=q0)&(B.q<=q1)&(B.edge>=m1)&(B.edges>=m2)&(B.edge<.15)&(B.edges<.15); print(f"{q0}-{q1} ours>={m1} neighbours>={m2}",res(B[k].drop_duplicates(["market","sd2"])))
