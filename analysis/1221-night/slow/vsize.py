"""More confidence = more money? Profit per buy by the size of the gap, and staking in proportion to it (same average stake). Gaps above 15c included."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import multi, vexit; from multi import OLD,NEW
def buys(A,gap,nmax,l0,l1,q0,q1,m,mx=.5):
    X=A[(A.left>=l0)&(A.left<=l1)&(A.q>=q0)&(A.q<=q1)&(A.edge>=m)&(A.edge<mx)&(A["size"]*A.q>=5)].sort_values(["market","ts"],kind="stable"); mk=X.market.values; ts=X.ts.values; keep=np.zeros(len(X),bool); cur=None
    for i in range(len(X)):
        if mk[i]!=cur: cur,last,n=mk[i],-1e12,0
        if n<nmax and ts[i]>=last+gap: keep[i]=True; last=ts[i]; n+=1
    return X[keep]
def run(A,nx,minl,**k):
    P=buys(A,**k); R=vexit.sell(A,P,0.,nxt=nx,minl=minl); R["edge"]=P.edge.values; R["f"]=P.f.values; return R
def show(nm,R,key):
    y=(R.pnl/R.q).values; x=(R.h/R.q).values; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; R=R.assign(y=y,free=y-bb*x)
    for a,b in ((.03,.04),(.04,.05),(.05,.07),(.07,.10),(.10,.15),(.15,.5)):
        g=R[(R.edge>=a)&(R.edge<b)]
        if len(g)<8: continue
        w=g.groupby(key).free.agg(["sum","size"]); m0=g.free.mean(); t=m0/(np.sqrt(((w["sum"]-w["size"]*m0)**2).sum())/len(g)); print(f"  {nm:16s} gap {100*a:2.0f}-{100*b:2.0f}c: {len(g):5d} buys, free {100*m0:+5.1f}% (t {t:+.1f}), sd {100*g.y.std():.0f}%, price {g.q.mean():.2f}, sold {g.sold.mean():.2f}")
    for sn,s in {"fixed":np.ones(len(R)),"~ gap (max 15c)":np.minimum(R.edge,.15).values,"~ gap/(1-price)":np.minimum(R.edge/(1-R.q),.4).values,"~ gap/sqrt(p(1-p))":np.minimum(R.edge/np.sqrt(R.q*(1-R.q)),.4).values}.items():
        s=s/s.mean(); d=R.assign(rr=R.y*50*s,D=R.ts//86400).groupby("D").rr.sum(); fr=(R.free*s).mean(); print(f"  {nm:16s} stake {sn:20s} free {100*fr:+.1f}% raw/day {d.mean():+6.0f} sd {d.std():4.0f} ratio {d.mean()/d.std():.2f} up {100*(d>0).mean():.0f}%  worst {d.min():.0f}")
if __name__=="__main__":
    K=dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.9,m=.03)
    for nm,S in {"hourly OLD":OLD,"hourly NEW":NEW}.items(): show(nm+" 3s",run(S[3],2,1.,**K),"market")
    K=dict(q0=.3,q1=.95,m=.03,gap=600,nmax=5,l0=15,l1=175); O={c:pd.read_pickle(f"oos-n-{c}.pkl") for c in ("btc","eth")}
    show("noon all",pd.concat([run(O["btc"][3],2,2.,**K),run(O["eth"][3],2,2.,**K),run(pd.read_pickle("B3h.pkl"),2,2.,**K)]),"T")
