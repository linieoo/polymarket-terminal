"""The futures' lead in the slower markets on every live offer, what is left at the end at the real result (or the middle of the book).  endcheck2.py FUT1S.json.gz"""
import sys, numpy as np, pandas as pd, tapefut2 as t2, tapefut as q, tapeseq, endval, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
W=endval.results(); E,_=endval.ends(t2.M,"result",W)
def go(b): tapeseq.ENDS=E; return b,t2.go(b)[1]
if __name__=="__main__":
    R=(("v17",0.,.04,-.01),("v28",0.,.02,0.),("v19",.5,.03,-.01),("v22",.5,.02,-.01),("v25",1.,.02,0.)); J=[(lam,m,x,l,be,fr,False) for _,lam,m,x in R for l in (0,1) for be,fr in ((0.,0),(1.,0))]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for nm,lam,m,x in R:
        for l in (0,1): print(nm,"5 s later" if l else "at once  "," | ".join(f"{n}: {q.f(Z[lam,m,x,l,be,0,False])}" for n,be in (("coin",0.),("futures",1.))),flush=True)
