"""Is the early exit real? Older Bitcoin prices for both decisions, and the sale only at the NEXT price somebody sold at, `nxt` s or more after the signal, whatever it is"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings, os, pickle; warnings.filterwarnings("ignore")
import hist, oos
from multi import OLD,NEW,buys
def run(A,d,wait=5,minl=1.,m=.03,nxt=0,AX=None):
    """AX: the table whose fair price decides the exit (same rows, other age)"""
    P=buys(A,300,5,4,50,.5,.98,m); g=(A if AX is None else AX); g=g[g["size"]*g.q>=1].sort_values(["market","ts"],kind="stable"); mk=g.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; loc={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; ts=g.ts.values; y=g.yes.values; pm=1-g.q.values; f=1-g.f.values; H=(g.ret-g.hret).values; left=g.left.values; won=1-g.won.values; out=[]
    for r in P.itertuples():
        h0=r.ret-r.hret; a,b=loc.get(r.market,(0,0)); i=slice(a,b); side=y[i]!=r.yes; ok=(ts[i]>=r.ts+wait)&side&(left[i]>=minl); fee=.01*pm[i]*(1-pm[i]); hit=np.nonzero(ok&(pm[i]-fee>=f[i]+d))[0]
        if len(hit) and nxt: 
            n=np.nonzero(side&(ts[i]>=ts[a+hit[0]]+nxt))[0]; hit=n[:1]
        if len(hit)==0: out.append((r.market,r.ts,r.q,r.ret,h0,r.left,0,0.,0.)); continue
        k=a+hit[0]; sale=pm[k]-fee[hit[0]]; out.append((r.market,r.ts,r.q,sale-r.q-.01*r.q*(1-r.q),h0+H[k],(ts[k]-r.ts)/60,1,sale-won[k],H[k]))
    return pd.DataFrame(out,columns=["market","ts","q","pnl","h","hold","sold","leg","legh"])
def ev(R):
    P=pd.concat(R); n=len(R); y=(P.pnl/P.q).values; x=(P.h/P.q).values; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; P["hs"]=y-bb*x; w=P.groupby("market").agg(s=("hs","sum"),n=("hs","size")); m0=w.s.sum()/w.n.sum(); t=m0/(np.sqrt(((w.s-w.n*m0)**2).sum())/w.n.sum()); days=(P.ts.max()-P.ts.min())/86400; L=P[P.sold>0]; v=(L.leg-.91*L.legh); q=L.assign(v=v).groupby("market").v.agg(["sum","size"]); lm=q["sum"].sum()/q["size"].sum(); lt=lm/(np.sqrt(((q["sum"]-q["size"]*lm)**2).sum())/q["size"].sum())
    return f"{len(P)/n/days:4.0f}/day sold {P.sold.mean():.2f} hold {P.hold.mean():4.1f} min raw {100*y.mean():+.1f}% free {100*m0:+.1f}% (t {t:+.1f}) | value of selling instead of holding {100*lm:+.1f}c a share (t {lt:+.1f})"
def table(task,lag):
    p=f"lag-{task}-{lag}.pkl"
    if os.path.exists(p): return pd.read_pickle(p)
    if task=="OLD": G,M,T=oos.hourly("btc"); M["T"]=M["T"].astype(int); A=hist.join(G,M[["lo","hi","T","win"]],T,lag); A["T"]=A["T"].astype(int); pd.to_pickle(A,p); return A
if __name__=="__main__":
    for nm,S in (("OLD",OLD),("NEW",NEW)):
        for i,age in ((0,0),(1,1),(3,3),(4,5)): print(nm,f"age {age} s, at once, fair+2c:",ev([run(S[i],.02)]))
        for i,age in ((1,1),(3,3),(4,5)): print(nm,f"age {age} s, next print 2+ s later:",ev([run(S[i],.02,nxt=2)]))
        print(nm,"age 3 s, next print 10+ s later:",ev([run(S[3],.02,nxt=10)]))
