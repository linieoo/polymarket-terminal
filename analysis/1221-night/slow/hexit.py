"""Hourly bot h5 (3c under fair, up to 5 buys 5 minutes apart) that sells early: at the first price a real taker SOLD our side for that is at least fair + d after the fee (from `wait` s after the buy)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW,buys
def run(A,d,wait=5,minl=1.,m=.03):
    P=buys(A,300,5,4,50,.5,.98,m); g=A[A["size"]*A.q>=1].sort_values(["market","ts"],kind="stable"); mk=g.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; loc={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; ts=g.ts.values; y=g.yes.values; pm=1-g.q.values; f=1-g.f.values; H=(g.ret-g.hret).values; left=g.left.values; out=[]
    for r in P.itertuples():
        a,b=loc[r.market]; i=slice(a,b); ok=(ts[i]>=r.ts+wait)&(y[i]!=r.yes)&(left[i]>=minl); fee=.01*pm[i]*(1-pm[i]); hit=np.nonzero(ok&(pm[i]-fee>=f[i]+d))[0]; h0=r.ret-r.hret
        if d>5 or len(hit)==0: out.append((r.market,r.ts,r.q,r.ret,h0,r.left,0)); continue
        k=a+hit[0]; out.append((r.market,r.ts,r.q,pm[k]-fee[hit[0]]-r.q-.01*r.q*(1-r.q),h0+H[k],(ts[k]-r.ts)/60,1))
    return pd.DataFrame(out,columns=["market","ts","q","pnl","h","hold","sold"])
def ev(AA,**k):
    P=pd.concat([run(A,**k) for A in AA]); y=(P.pnl/P.q).values; x=(P.h/P.q).values; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; P["hs"]=y-bb*x; P["rr"]=y; w=P.groupby("market").agg(s=("hs","sum"),n=("hs","size")); m0=w.s.sum()/w.n.sum(); t=m0/(np.sqrt(((w.s-w.n*m0)**2).sum())/w.n.sum()); days=(P.ts.max()-P.ts.min())/86400; D=P.assign(D=P.ts//86400).groupby("D").rr.sum()*50/len(AA)
    return f"{len(P)/len(AA)/days:4.0f}/day sold {P.sold.mean():.2f} hold {P.hold.mean():4.1f} min raw {100*y.mean():+.1f}% sd {100*y.std():.0f}% free {100*m0:+.1f}% (t {t:+.1f}) ${50*len(P)/len(AA)/days*m0:+.0f}/day, raw day {D.mean():+.0f} sd {D.std():.0f} worst {D.min():.0f}"
if __name__=="__main__":
    for nm,k in {"hold to the end":dict(d=9),"sell at fair":dict(d=0),"sell at fair+1c":dict(d=.01),"sell at fair+2c":dict(d=.02),"sell at fair+3c":dict(d=.03),"sell at fair-1c":dict(d=-.01),"sell at fair+5c":dict(d=.05)}.items(): print(f"{nm:18s} OLD",ev([OLD[i] for i in (1,3)],**k),"\n"+" "*19+"NEW",ev([NEW[i] for i in (1,3)],**k))
