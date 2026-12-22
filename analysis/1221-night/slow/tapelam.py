"""How much of the usual gap to take out, judged on every live offer of tonight's tape (slower markets, $20, one order a side)"""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd, sys
from concurrent.futures import ProcessPoolExecutor
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] not in("15m","5m")}
def go(a):
    lam,m,x,late=a; N=tapeadj.adjust(M,lam) if lam else M; P=tapeseq.sim(N,m,x,20.,late); return a,P
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.0f}, no direction {P.free.sum():+6.1f} = {100*P.free.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f})"
if __name__=="__main__":
    T=np.concatenate([v[:,0] for v in M.values()]); print(len(M),"markets",pd.to_datetime(T.min(),unit="s"),"-",pd.to_datetime(T.max(),unit="s"),flush=True)
    with ProcessPoolExecutor(4) as ex:
        R=dict(ex.map(go,[(lam,m,x,l) for lam in (0.,.5,1.) for m in (.02,.03,.04) for x in (0.,) for l in (0,1)]))
    for (lam,m,x,l),P in R.items(): print(f"less {lam:.1f} of the usual gap, {100*m:.0f}c, {'5 s later' if l else 'at once  '}: {f(P)}")
