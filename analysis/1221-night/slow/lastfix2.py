"""What the fix of the last 100 s is worth to the rules in the short windows, on every live offer; leftovers at the real result (or the middle).  lastfix2.py"""
import numpy as np, pandas as pd, tape, tapeseq, tapeadj, lastfix, endval, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind
tape.vols(); M0={k:v for k,v in tape.load().items() if kind(k)[1] in("5m","15m")}; M={"as it is":M0,"fixed":lastfix.fix(M0)}; W=endval.results(); E={h:endval.ends(M0,h,W)[0] for h in ("middle","result")}
def go(a):
    v,h,lam,m,x,l=a; tapeseq.ENDS=E[h]; N=tapeadj.adjust(M[v],lam) if lam else M[v]; return a,tapeseq.sim(N,m,x,20.,l,gap=60.)
def f(P):
    g=P.groupby("T").free.sum(); u=P.groupby("T").put.sum(); r=P.free.sum()/P.put.sum(); se=np.sqrt(((g-r*u)**2).sum())/P.put.sum(); return f"{P.buys.sum():3d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+5.0f}, no direction {P.free.sum():+6.1f} = {100*r:+5.1f}% ± {100*se:.1f}"
if __name__=="__main__":
    J=[(v,h,lam,.04,x,l) for v in M for h in E for lam in (0.,1.) for x in (-.01,9.) for l in (0,1)]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for lam in (0.,1.):
        for x in (-.01,9.):
            for l in (0,1):
                for h in E:
                    for kd in ("15m","5m"): print("usual gap out" if lam else "our price    ","sold at fair" if x<1 else "held        ","5 s later" if l else "at once  ",f"left at {h:6s}",f"{kd:3s} | "+" | ".join(f"{v}: {f(P[(P.kind==kd)&(P.coin!='btc')])}" for v in M for P in [Z[v,h,lam,.04,x,l]]),flush=True)
