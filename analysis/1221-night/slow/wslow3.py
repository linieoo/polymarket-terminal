"""Does it add anything to our own fair price that a good wallet is buying too? And does copying them later still pay (December, wallets picked on November)?"""
import numpy as np, pandas as pd
A=pd.read_pickle("wslowA.pkl"); S=pd.read_pickle("wslow.pkl"); A["lefth"]=(A["T"]-A.ts)/3600
good=set(S[S.t0>1.7].index); bad=set(S[S.t0<-1].index); A["who"]=np.where(A.wallet.isin(good),"good",np.where(A.wallet.isin(bad),"bad","other")); D=A[A.half&(A.lefth>.25)].copy()
def line(X,nm,w="usd"):
    if len(X)<20: return f"{nm:34s} {len(X)}"
    r=X.h.sum()/X.usd.sum() if w=="usd" else (X.hret/X.q).mean(); e=X.assign(v=X.h if w=="usd" else X.hret/X.q).groupby("T").v.sum(); return f"{nm:34s} n {len(X):6d} ${X.usd.sum():11,.0f} price {np.average(X.q,weights=X.usd):.2f} | {100*r:+.2f}% (t {e.mean()/e.std()*len(e)**.5:+.1f})"
for lo,hi in ((-.05,-.01),(-.01,.01),(.01,.02),(.02,.05),(.05,.15)):
    for w in ("good","other","bad"): print(line(D[(D.edge>lo)&(D.edge<=hi)&(D.who==w)&(D.q>.05)],f"edge {lo}..{hi} {w}"))
# copy: per market and side at most one buy; signal = a good wallet's buy; price = first other trade of the same side after d seconds
D=D.sort_values(["market","ts"],kind="stable").reset_index(drop=True); D["side2"]=D.yes.astype(int)
def copy(d,m,mode,qlo=.05,qhi=.98,minusd=20,within=900,pick="good",need2=True):
    o=[]
    for (mk,sd),g in D.groupby(["market","side2"],sort=False):
        s=np.nonzero((g.who.values==pick)&(g.usd.values>=minusd)&((g.edge.values>=m) if mode!="blind" else True))[0]; ts=g.ts.values
        for i in s:
            j=np.nonzero((ts>=ts[i]+d)&(ts<=ts[i]+d+within)&(g.q.values>=qlo)&(g.q.values<=qhi)&((g.edge.values>=m) if (mode!="blind" and need2) else (g.q.values<=g.q.values[i]+.02)))[0]
            if len(j): o.append(g.index[j[0]]); break
    return D.loc[o]
def res(P):
    if len(P)<20: return f"{len(P)} buys"
    r=P.hret/P.q; e=r.groupby(P["T"]).sum(); a=P["T"]<P["T"].median(); return f"{len(P):4d} buys price {P.q.mean():.2f} raw {100*(P.ret/P.q).mean():+.1f}% | direction-free {100*r.mean():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f}) halves {100*r[a].mean():+.1f}/{100*r[~a].mean():+.1f}"
for d in (30,300):
    print(f"copy {d}s later, blind (price at most 2c worse), .05-.98:",res(copy(d,0,"blind"))); print(f"copy {d}s later, blind, favourites .5-.98:",res(copy(d,0,"blind",qlo=.5)))
    for m in (.01,.02,.03): print(f"copy {d}s later, our edge >= {m} then and now:",res(copy(d,m,"both")),"| favourites:",res(copy(d,m,"both",qlo=.5)))
# our own rule without them, same days: first trade of a market and side with edge >= m
for m in (.01,.02,.03):
    for nm,X in (("everybody",D),("not good",D[D.who!="good"])):
        P=X[(X.edge>=m)&(X.edge<.15)&(X.q>=.5)&(X.q<=.98)&(X.usd>=5)].drop_duplicates(["market","side2"]); print(f"our rule alone edge >= {m} favourites, first trade by {nm}:",res(P))
