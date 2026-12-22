"""Does it help to buy only while the book is tight? Every live offer of tonight's tape (slower markets, $20, one order a side), by the widest spread allowed"""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd, sys, inspect
from concurrent.futures import ProcessPoolExecutor
src=inspect.getsource(tapeseq.sim).replace("def sim(M,","def simsp(M,sp,").replace("if not np.isfinite(ask) or","if not np.isfinite(ask) or not (np.isfinite(bid) and ask-bid<=sp+1e-9) or"); assert "ask-bid<=sp" in src
ns=dict(np=np,pd=pd,kind=tape.kind,fee=tape.fee,deltas=tape.deltas,end_of=tape.end_of,LIM=tapeseq.LIM); exec(src,ns); simsp=ns["simsp"]
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] not in("15m","5m")}
def go(a):
    lam,m,sp,late=a; N=tapeadj.adjust(M,lam) if lam else M; return a,simsp(N,sp,m,0.,20.,late)
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.0f}, no direction {P.free.sum():+6.1f} = {100*P.free.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f})"
if __name__=="__main__":
    J=[(lam,m,sp,l) for lam in (0.,.5,1.) for m in (.02,.03) for sp in (.01,.02,.03,.05,1.) for l in (0,1)]
    with ProcessPoolExecutor(4) as ex: R=dict(ex.map(go,J))
    for lam in (0.,.5,1.):
        for m in (.02,.03):
            for sp in (.01,.02,.03,.05,1.): print(f"less {lam:.1f} usual, {100*m:.0f}c, spread up to {100*sp:3.0f}c | at once {f(R[lam,m,sp,0])} | 5 s later {f(R[lam,m,sp,1])}")
