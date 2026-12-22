"""Every live offer of the night in the short windows of Ether, Solana, XRP (5 s tape): sold at the fair price or held to the end? By margin, usual gap out or not, at once / 5 s later.  Plain profit."""
import tape, tapeseq, tapeadj, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] in("15m","5m")}
def go(a):
    lam,m,x,l=a; N=tapeadj.adjust(M,lam) if lam else M; return a,tapeseq.sim(N,m,x,20.,l,gap=60.)
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").raw.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.0f} = {100*P.raw.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f}), no direction {P.free.sum():+6.0f}"
if __name__=="__main__":
    J=[(lam,m,x,l) for lam in (0.,1.) for m in (.02,.04,.06) for x in (-.01,9.) for l in (0,1)]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for kd in ("5m","15m"):
        for cs in (("eth","sol","xrp"),("btc",)):
            for lam in (0.,1.):
                for m in (.02,.04,.06):
                    print(f"{kd} {'/'.join(cs):12s} usual gap {lam:.0f} {100*m:.0f}c | "+" | ".join(f"{'sold' if x<1 else 'held'} {'5 s later' if l else 'at once'}: {f(P[(P.kind==kd)&P.coin.isin(cs)])}" for x in (-.01,9.) for l in (0,1) for P in [Z[lam,m,x,l]]),flush=True)
