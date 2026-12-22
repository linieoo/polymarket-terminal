"""How much of the last-trade price is bid-ask bounce? Variance of short moves against long ones, and does a smoothed price make the rule better in 15-minute windows"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, w15b, warnings; warnings.filterwarnings("ignore")
class Smooth:
    def __init__(s,X,w): s.X,s.w,s.s0,s.end=X,w,X.s0,X.end
    def __call__(s,t): return sum(s.X(np.asarray(t)-k) for k in range(s.w))/s.w
    def __getattr__(s,k): return getattr(s.X,k)
coin=sys.argv[1]; G=fix15.Fix15(coin); X=G.X; t=np.arange(int(X.end)-8*86400,int(X.end)-100); x=np.log(X(t)); r=lambda k:np.mean((x[k:]-x[:-k])**2)/k
print(coin,"price",round(float(X(X.end-200)),4),"| variance per second of k-second moves against 300 s:",{k:round(r(k)/r(300),2) for k in (1,2,3,5,10,30,60)},"| bounce size bp",round(1e4*np.sqrt(max(0,(r(1)-r(60))/2)),2),"| sd of a 1-minute move bp",round(1e4*np.sqrt(60*r(300)),1))
w15.hist.Fix=lambda *a,**k:G; fr=sys.argv[2]
for w in (1,2,3,5):
    G.X=Smooth(X,w) if w>1 else X; A5=w15.load(coin,lags=(1,2)); 
    for ag,A in zip((1,2),A5):
        A=A[A["T"]>=pd.Timestamp(fr,tz="UTC").timestamp()]
        for m in (.04,):
            z=w15b.res(A,m); g=A[(A.left>=1.5)&(A.q>=.1)&(A.q<=.9)]; y=(g.ret-.9*(g.ret-g.hret)+.01*g.q*(1-g.q)).values; e=(g.edge+.01*g.q*(1-g.q)).values; b=(e*y).sum()/(e*e).sum(); print(f"   average of {w} s, newest {ag} s old: {100*m:.0f}c {w15b.tst(z.f,z['T'])} | slope of the result on our gap {b:+.3f}, gap sd {100*e.std():.1f}c",flush=True)
