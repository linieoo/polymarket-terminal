"""Early exit for the last-two-hours rule (v4: 15-120 min before noon, .60-.98, 2c under fair) and for its several-buys version: sale at the first price somebody sold our side for that pays fair + d, or at the next print 2+ s later"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys
def sell(A,P,d,wait=5,minl=2.,nxt=0):
    g=A[A["size"]*A.q>=1].sort_values(["market","ts"],kind="stable"); mk=g.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; loc={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; ts=g.ts.values; y=g.yes.values; pm=1-g.q.values; f=1-g.f.values; H=(g.ret-g.hret).values; left=g.left.values; won=1-g.won.values; out=[]
    for r in P.itertuples():
        h0=r.ret-r.hret; a,b=loc.get(r.market,(0,0)); i=slice(a,b); side=y[i]!=r.yes; ok=(ts[i]>=r.ts+wait)&side&(left[i]>=minl); fee=.01*pm[i]*(1-pm[i]); hit=np.nonzero(ok&(pm[i]-fee>=f[i]+d))[0]
        if len(hit) and nxt: hit=np.nonzero(side&(ts[i]>=ts[a+hit[0]]+nxt))[0][:1]
        if len(hit)==0: out.append((r.market,r.T,r.ts,r.q,r.ret,h0,r.left,0,np.nan)); continue
        k=a+hit[0]; sale=pm[k]-fee[hit[0]]; out.append((r.market,r.T,r.ts,r.q,sale-r.q-.01*r.q*(1-r.q),h0+H[k],(ts[k]-r.ts)/60,1,sale-won[k]-.86*H[k]))
    return pd.DataFrame(out,columns=["market","T","ts","q","pnl","h","hold","sold","leg"])
def ev(R):
    P=pd.concat(R); n=len(R); y=(P.pnl/P.q).values; x=(P.h/P.q).values; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; P["hs"]=y-bb*x; w=P.groupby("T").agg(s=("hs","sum"),n=("hs","size")); m0=w.s.sum()/w.n.sum(); t=m0/(np.sqrt(((w.s-w.n*m0)**2).sum())/w.n.sum()); D=P.assign(rr=P.pnl/P.q*50/n).groupby("T").rr.sum(); days=(P["T"].max()-P["T"].min())/86400+1
    return f"{len(P)/n:4.0f} buys sold {P.sold.mean():.2f} hold {P.hold.mean():3.0f} min | raw {100*y.mean():+.1f}% sd {100*y.std():.0f}% | free {100*m0:+.1f}% (t {t:+.1f}) | $50: day {D.sum()/days:+.0f} sd {D.std():.0f} worst {D.min():.0f} | selling vs holding {100*P.leg.mean():+.1f}c"
if __name__=="__main__":
    O=pd.read_pickle("oos-n-btc.pkl"); B=pd.read_pickle("B3h.pkl"); S={"Sep-Oct BTC":[O[1],O[3]],"Nov-Dec BTC+ETH":[B]}
    for nm,AA in S.items():
        for rn,k in {"1 buy":dict(gap=0,nmax=1),"every 10 min, 5":dict(gap=600,nmax=5)}.items():
            P=[buys(A,l0=15,l1=120,q0=.6,q1=.98,m=.02,**k) for A in AA]
            for en,(d,nx) in {"hold":(9,0),"fair+0 next":(0,2),"fair+1c next":(.01,2),"fair+2c next":(.02,2),"fair+0 at once":(0,0)}.items(): print(f"{nm:16s} {rn:16s} {en:15s}",ev([sell(A,p,d,nxt=nx) for A,p in zip(AA,P)]),flush=True)
