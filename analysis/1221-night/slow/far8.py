"""Booked profit by day of the far-ahead rule (a sale counts on its day, the rest on the day the market ends). far8.py -> far/booked.pkl"""
import sys; import numpy as np, pandas as pd, adjb
from calm2 import later
from concurrent.futures import ProcessPoolExecutor
def book(a):
    kind,c,o=a; A=pd.read_pickle(f"far/{kind}-{c}.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); g=adjb.base(A,W=3600,skip=3,nmin=3); ok=np.isfinite(g); f=np.clip(A.f.values-np.nan_to_num(g),.001,.999); q=A.q.values; fee=A.fee.fillna(.01).values*q*(1-q); H=A.left.values/60; en=ok&(H>=o["h0"])&(H<o["h1"])&(f-q-fee>=.02)&(q>=.1)&(q<=.95); ex=ok&(f-q-fee>=o.get("y",.01))
    if o.get("late"): en&=later(A.market.values,A.yes.values,A.ts.values,en,2.); ex&=later(A.market.values,A.yes.values,A.ts.values,ex,2.)
    M,ts,yes,sz,T,won=A.market.values,A.ts.values,A.yes.values,A["size"].values,A["T"].values,A.won.values.astype(float); pos={}; last={}; R=[]
    for i in np.nonzero(en|ex)[0]:
        if ex[i]:
            p=pos.get((M[i],not yes[i]))
            if p and p[0]>1e-6: x=min(p[0],sz[i]); d=p[1]*x/p[0]; R.append((ts[i],x*(1-q[i]-fee[i])-d,0.)); p[1]-=d; p[0]-=x; continue
        if en[i] and ts[i]>=last.get(M[i],-1e12)+60:
            k=(M[i],bool(yes[i])); p=pos.get(k); x=min((o["usd"]-(p[1] if p else 0.))/q[i],sz[i])
            if x*q[i]<1: continue
            if p is None: p=pos[k]=[0.,0.,T[i],won[i]]
            p[0]+=x; p[1]+=x*(q[i]+fee[i]); last[M[i]]=ts[i]; R.append((ts[i],0.,x*q[i]))
    for p in pos.values():
        if p[0]>1e-6: R.append((p[2],p[0]*p[3]-p[1],0.))
    return R
if __name__=="__main__":
    out={}
    for usd in (20.,50.):
        for y in (-.01,.01):
            for late in (0,1):
                J=[(k,c,dict(usd=usd,late=late,y=y,h0=3 if k!="hit" else 0,h1=72 if k!="hit" else 2000)) for k in ("above","between","hit","daily") for c in ("btc","eth")]
                with ProcessPoolExecutor(4) as ex: R=[x for r in ex.map(book,J) for x in r]
                D=pd.DataFrame(R,columns=["ts","pnl","put"]); D=D.groupby(pd.to_datetime(D.ts//86400*86400,unit="s"))[["pnl","put"]].sum().reindex(pd.date_range("2026-10-31","2026-12-20"),fill_value=0.); out[usd,y,late]=D; x=D.pnl
                print(f"${usd:.0f}, sells at fair {100*y:+.0f}c, {'2 s late' if late else 'first   '}: {x.mean():+6.1f}/day sd {x.std():.0f} up {100*(x>0).mean():.0f}% worst {x.min():.0f} t {x.mean()/x.std()*len(x)**.5:.1f} | put ${D.put.mean():.0f}/day = {100*x.sum()/D.put.sum():+.1f}% | weeks "+" ".join(f"{v:+.0f}" for v in x.groupby(np.arange(len(x))//7).sum())+f" | since 15 Dec {x['2026-12-15':].mean():+.0f}",flush=True)
    pd.to_pickle(out,"far/booked.pkl")
