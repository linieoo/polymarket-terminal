"""Five-minute windows on every live offer (5 s tape, since 09:10 UTC): v20's rule and wider ones, by coin; the coin's own move taken out right after the look"""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd, os
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); r=P.groupby("T").raw.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.1f} (t {r.sum()/max((r**2).sum()**.5,1e-9):+.1f}), no direction {P.free.sum():+6.1f} = {100*P.free.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f})"
tape.vols(); A=tape.load()
for kd in ("5m","15m"):
    M={k:v for k,v in A.items() if tape.kind(k)[1]==kd}
    if not M: continue
    t=np.concatenate([v[:,0] for v in M.values()]); print("==",kd,len(M),"markets",pd.to_datetime(t.min(),unit="s"),"-",pd.to_datetime(t.max(),unit="s"))
    for lam in (0.,1.):
        N=tapeadj.adjust(M,lam) if lam else M
        for m in (.02,.04,.06):
            for late in (0,1):
                P=tapeseq.sim(N,m,-.01,20.,late,gap=60.); print(f" less {lam:.0f}, {100*m:.0f}c {'5 s later' if late else 'at once  '} | "+" | ".join(f"{c} {f(P[P.coin==c])}" for c in ("btc","eth","sol","xrp")))
