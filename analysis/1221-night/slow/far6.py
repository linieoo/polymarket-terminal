"""How much money the far-ahead rule binds at once. far6.py USD [late|opp]"""
import sys; import numpy as np, pandas as pd, far3
from concurrent.futures import ProcessPoolExecutor
import adjb
from calm2 import later
def bound(a):
    kind,c,o=a; A=pd.read_pickle(f"far/{kind}-{c}.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); g=adjb.base(A,W=3600,skip=3,nmin=3); ok=np.isfinite(g); f=np.clip(A.f.values-np.nan_to_num(g),.001,.999); q=A.q.values; fee=A.fee.fillna(.01).values*q*(1-q); H=A.left.values/60; en=ok&(H>=o["h0"])&(H<o["h1"])&(f-q-fee>=.02)&(q>=.1)&(q<=.95); ex=ok&(f-q-fee>=-.01)
    if o.get("late"): en&=later(A.market.values,A.yes.values,A.ts.values,en,2.); ex&=later(A.market.values,A.yes.values,A.ts.values,ex,2.)
    M,ts,yes,sz,T=A.market.values,A.ts.values,A.yes.values,A["size"].values,A["T"].values; pos={}; last={}; R=[]
    for i in np.nonzero(en|ex)[0]:
        if ex[i]:
            p=pos.get((M[i],not yes[i]))
            if p and p[0]>1e-6: x=min(p[0],sz[i]); d=p[1]*x/p[0]; p[1]-=d; p[0]-=x; R.append((ts[i],-d)); continue
        if en[i] and ts[i]>=last.get(M[i],-1e12)+60:
            k=(M[i],bool(yes[i])); p=pos.get(k); x=min((o["usd"]-(p[1] if p else 0.))/q[i],sz[i])
            if x*q[i]<1: continue
            if p is None: p=pos[k]=[0.,0.,T[i]]
            p[0]+=x; p[1]+=x*(q[i]+fee[i]); last[M[i]]=ts[i]; R.append((ts[i],x*(q[i]+fee[i])))
    for p in pos.values(): R.append((p[2],-p[1]))
    return R
if __name__=="__main__":
    usd=float(sys.argv[1]); late=len(sys.argv)>2 and sys.argv[2]=="late"
    J=[(k,c,dict(usd=usd,late=late,h0=3 if k!="hit" else 0,h1=72 if k!="hit" else 2000)) for k in ("above","between","hit") for c in ("btc","eth")]
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(bound,J))
    for nm,S in (("noon",R[:4]),("hit",R[4:]),("all",R)):
        D=pd.DataFrame([x for r in S for x in r],columns=["ts","d"]).sort_values("ts"); s=D.d.cumsum().values; w=np.diff(np.r_[D.ts.values,D.ts.values[-1]]); o=np.argsort(s); cw=np.cumsum(w[o])/w.sum(); print(f"${usd:.0f}{' late' if late else ''} {nm}: bound on average ${(s*w).sum()/w.sum():.0f}, 95% of the time under ${s[o][np.searchsorted(cw,.95)]:.0f}, at most ${s.max():.0f}")
