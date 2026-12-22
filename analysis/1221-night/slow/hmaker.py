"""Hourly windows as a maker: a bid on the favourite `m` under our fair price (as old as `lag`), filled only by takers whose own price was worse than our bid (we would have been first in line). Price paid = our bid, no fee."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings("ignore")
import slope
OLD=pd.read_pickle("oos-h-btc.pkl"); NEW=pickle.load(open("hc.pkl","rb"))
def fills(A,m,l0,l1,b0,b1,gap,nmax,strict=1,tick=.01):
    X=A[(A.left>=l0)&(A.left<=l1)&(A["size"]*(1-A.q)>=5)]; ff=1-X.f.values; b=np.floor((ff-m)/tick+1e-9)*tick; pm=1-X.q.values; ok=(b>=b0)&(b<=b1)&((pm<b-1e-9) if strict else (pm<=b+1e-9)); X=X[ok].assign(b=b[ok],pm=pm[ok]); w=1-X.won.values; X["mret"]=w-X.b; X["mh"]=X.mret+(X.ret-X.hret); X=X.sort_values(["market","ts"],kind="stable"); mk=X.market.values; ts=X.ts.values; keep=np.zeros(len(X),bool); cur=None
    for i in range(len(X)):
        if mk[i]!=cur: cur,last,n=mk[i],-1e12,0
        if n<nmax and ts[i]>=last+gap: keep[i]=True; last=ts[i]; n+=1
    return X[keep]
def ev(AA,days,**k):
    P=pd.concat([fills(A,**k) for A in AA]); 
    if len(P)<40: return f"{len(P)} fills"
    y=(P.mret/P.b).values; x=((P.mret-P.mh)/P.b).values; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; P["hs"]=y-bb*x; w=P.groupby("market").agg(s=("hs","sum"),n=("hs","size")); m0=w.s.sum()/w.n.sum(); t=m0/(np.sqrt(((w.s-w.n*m0)**2).sum())/w.n.sum()); n=len(P)/len(AA)/days
    return f"{n:5.1f}/day at {P.b.mean():.3f} (trade {P.pm.mean():.3f}) raw {100*y.mean():+.1f}% slope {bb:.2f} free {100*m0:+.1f}% (t {t:+.1f}) ${50*n*m0:+.0f}/day"
if __name__=="__main__":
    dO=(OLD[0]["T"].max()-OLD[0]["T"].min())/86400; dN=(NEW[0]["T"].max()-NEW[0]["T"].min())/86400; print("days",round(dO,1),round(dN,1))
    for ages in ((1,2),(3,4)):
        print("quote age index",ages)
        for nm,k in {"fav, 1/window":dict(b0=.5,b1=.98,gap=0,nmax=1),"fav, 5 min apart, 5":dict(b0=.5,b1=.98,gap=300,nmax=5),"dog, 5 min apart, 5":dict(b0=.05,b1=.499,gap=300,nmax=5)}.items():
            for m in (0,.01,.02,.03,.05): print(f"{nm:22s} m {m:.2f} OLD",ev([OLD[a] for a in ages],dO,m=m,l0=4,l1=50,**k),"| NEW",ev([NEW[a] for a in ages],dN,m=m,l0=4,l1=50,**k))
