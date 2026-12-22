"""The v25/v19/v17-like rules on every live offer of the night, by kind of market"""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] not in("15m","5m")}
S={"v17":(0.,.04,-.01),"v19":(.5,.03,-.01),"v22":(.5,.02,-.01),"v25":(1.,.02,0.)}
def go(a):
    n,l=a; lam,m,x=S[n]; N=tapeadj.adjust(M,lam) if lam else M; return a,tapeseq.sim(N,m,x,20.,l)
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.0f}, no direction {P.free.sum():+6.1f} = {100*P.free.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f})"
if __name__=="__main__":
    with ProcessPoolExecutor(4) as ex: R=dict(ex.map(go,[(n,l) for n in S for l in (0,1)]))
    for n in S:
        P,Q=R[n,0],R[n,1]; print(f"{n}: at once {f(P)} | 5 s later {f(Q)}")
        for (kd,co),g in P.groupby(["kind","coin"]): print(f"    {kd:8s}{co} at once {f(g)} | 5 s later {f(Q[(Q.kind==kd)&(Q.coin==co)])}")
