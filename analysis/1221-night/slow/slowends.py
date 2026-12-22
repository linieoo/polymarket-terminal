"""The calm rule on every live offer of the slower markets, with what is left at the end at our price / the middle of the book / the real result. slowends.py [HHMM from]"""
import sys, numpy as np, pandas as pd, tape, tapeseq, tapeadj, endval, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] not in("5m","15m")}; W=endval.results(); E={h:endval.ends(M,h,W)[0] for h in ("result","middle")}
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); u=P.groupby("T").put.sum(); r=P.free.sum()/P.put.sum(); se=np.sqrt(((g-r*u)**2).sum())/P.put.sum(); return f"{P.buys.sum():3d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+5.0f}, no direction {P.free.sum():+6.1f} = {100*r:+5.1f}% ± {100*se:.1f}"
def go(a):
    h,lam,m,x,l=a; tapeseq.ENDS=E.get(h,{}); return a,tapeseq.sim(tapeadj.adjust(M,lam) if lam else M,m,x,20.,l)
if __name__=="__main__":
    R=(("v17",0.,.04,-.01),("v28",0.,.02,0.),("v19",.5,.03,-.01),("v22",.5,.02,-.01),("v25",1.,.02,0.)); J=[(h,lam,m,x,l) for h in ("fair","middle","result") for _,lam,m,x in R for l in (0,1)]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for nm,lam,m,x in R:
        for l in (0,1): print(nm,"5 s later" if l else "at once  "," | ".join(f"{h}: {f(Z[h,lam,m,x,l])}" for h in ("fair","middle","result")),flush=True)
