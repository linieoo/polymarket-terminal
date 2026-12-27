"""is Google's own spread worth it?  three-part price with the plain spread (a), with Google's (s), and half of it (m = geometric mean of both chances): log score by period, paired by day"""
from g3bets import *
Da,PMa,Qa,qa=build("gv_ga.pkl")
def price(new,old):
    D,PM,Q,q,P,W=fair(new,old,3); full=np.abs(D.h.values-np.round(D.h.values))<1e-3; k=(D.kind=="high").values&full&np.isfinite(P).all(1); X=D.loc[k,["ev","h","w","d"]].copy(); X["h"]=np.round(X.h).astype(int); return X.reset_index(drop=True),P[k],Q[k]
Xa,Pa,Qa=price("gv_ga.pkl","gv_go.pkl"); Xs,Ps,_=price("gv_gs.pkl","gv_gos.pkl"); m=Xa.reset_index().merge(Xs.reset_index(),on=["ev","h"],suffixes=("a","s")); A,S,Q=Pa[m.indexa],Ps[m.indexs],np.clip(Qa[m.indexa],1e-4,1); M=np.sqrt(np.maximum(A,1e-6)*np.maximum(S,1e-6)); M/=M.sum(1,keepdims=True); w=m.wa.values.astype(int); r=np.arange(len(w)); l=lambda P:-1000*np.log(np.maximum(P[r,w],1e-4)); la,ls,lm,lq=l(A),l(S),l(M),l(Q); d=pd.to_datetime(m.da); t=lambda x:(x.mean()/x.std()*len(x)**.5)
for h0,h1 in ((-36,-24),(-24,0),(0,8),(8,13),(-24,13)):
    for nm,c in (("to 13 Dec",d<"2026-12-14"),("since 14 Dec",d>="2026-12-14")):
        g=(m.h>=h0)&(m.h<h1)&c; f=lambda x:pd.Series(x[g.values]).groupby(m.da.values[g.values]).mean(); print(f"{h0:4d}..{h1:3d} {nm:12s} gain on the price: plain {np.mean(lq[g]-la[g]):+5.1f}, Google's spread {np.mean(lq[g]-ls[g]):+5.1f}, half {np.mean(lq[g]-lm[g]):+5.1f} | spread against plain {np.mean(la[g]-ls[g]):+5.1f} (t {t(f(la-ls)):+.1f}), half against plain {np.mean(la[g]-lm[g]):+5.1f} (t {t(f(la-lm)):+.1f})")
