"""Early sale with underdogs, more buys, other spacing (sale at the next print 2+ s after the signal, decisions on a 1 s and a 3 s old price)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW,buys
import vexit
def day(P): return P.assign(D=P.ts//86400,rr=P.pnl/P.q*50).groupby("D").rr.sum()
def ev(R):
    P=pd.concat(R); y=P.pnl/P.q; x=P.h/P.q; bb=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; f=y-bb*x; D=[day(p) for p in R]; m=np.mean([d.mean() for d in D]); s=np.mean([d.std() for d in D]); n=len(P)/len(R)/((P.ts.max()-P.ts.min())/86400); w=P.assign(f=f).groupby("market").f.agg(["sum","size"]); m0=f.mean(); t=m0/(np.sqrt(((w["sum"]-w["size"]*m0)**2).sum())/len(P))
    return f"{n:4.0f}/day hold {P.hold.mean():4.1f} free {100*m0:+.1f}% (t {t:+.1f}) day {m:+5.0f} sd {s:3.0f} ratio {m/s:+.2f} up {100*np.mean([(d>0).mean() for d in D]):.0f}%"
C={"fav 3c, 5 buys/5 min":dict(gap=300,nmax=5,q0=.5,q1=.98,m=.03,l0=4,l1=50),
"dog .15-.5 3c":dict(gap=300,nmax=5,q0=.15,q1=.499,m=.03,l0=4,l1=50),"dog .15-.5 5c":dict(gap=300,nmax=5,q0=.15,q1=.499,m=.05,l0=4,l1=50),"both sides 4c":dict(gap=300,nmax=5,q0=.15,q1=.98,m=.04,l0=4,l1=50),
"fav 3c, 10 buys/2 min":dict(gap=120,nmax=10,q0=.5,q1=.98,m=.03,l0=4,l1=50),"fav 3c, 20 buys/1 min":dict(gap=60,nmax=20,q0=.5,q1=.98,m=.03,l0=4,l1=50),"fav 4c, 10 buys/2 min":dict(gap=120,nmax=10,q0=.5,q1=.98,m=.04,l0=4,l1=50),
"fav 3c, 4-56 min":dict(gap=300,nmax=6,q0=.5,q1=.98,m=.03,l0=4,l1=56),"fav .5-.8":dict(gap=300,nmax=5,q0=.5,q1=.8,m=.03,l0=4,l1=50),"fav .8-.98":dict(gap=300,nmax=5,q0=.8,q1=.98,m=.03,l0=4,l1=50)}
if __name__=="__main__":
    for nm,k in C.items(): print(f"{nm:24s} OLD",ev([vexit.sell(OLD[i],buys(OLD[i],**k),0.,nxt=2,minl=1.) for i in (1,3)]),"| NEW",ev([vexit.sell(NEW[i],buys(NEW[i],**k),0.,nxt=2,minl=1.) for i in (1,3)]),flush=True)
