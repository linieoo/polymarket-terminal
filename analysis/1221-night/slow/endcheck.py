"""Short windows on the live tape again, with what is left at the end at its real worth. endcheck.py"""
import sys, numpy as np, pandas as pd, tapefut2 as t2, tapefut as q, tapeseq, endval, lastfix, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
t2.M=lastfix.fix(t2.M); W=endval.results(); E={h:endval.ends(t2.M,h,W) for h in ("result","middle")}; print({h:e[1] for h,e in E.items()})
def go(a):
    h,b=a; tapeseq.ENDS=E[h][0] if h in E else {}; return a,t2.go(b)[1]
if __name__=="__main__":
    J=[(h,(lam,.04,-.01,l,be,fr,True)) for h in ("fair","middle","result") for lam in (0.,1.) for l in (0,1) for be,fr in ((0.,1),(0.,0),(1.,0))]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for lam in (0.,1.):
        for l in (0,1):
            for h in ("fair","middle","result"): print("usual gap out" if lam else "our price    ","5 s later" if l else "at once  ",f"left over at {h:6s} | "+" | ".join(f"{n}: plain {Z[h,(lam,.04,-.01,l,be,fr,True)].raw.sum():+5.0f}, {q.f(Z[h,(lam,.04,-.01,l,be,fr,True)])}" for n,(be,fr) in (("coin live",(0.,1)),("1 s old",(0.,0)),("futures",(1.,0)))),flush=True)
