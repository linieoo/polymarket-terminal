"""The calm rule on every live offer (tapeseq.py) with half of our usual gap to the market's middle of the last W seconds taken out of our price. tapeadj.py"""
import numpy as np, pandas as pd, tape, tapeseq, warnings; warnings.filterwarnings("ignore")
def adjust(M,lam,W=300.,skip=3.,nmin=6,wide=.08):
    out={}
    for k,A in M.items():
        t,S,f,b,bu,a,au=A.T; ok=np.isfinite(b)&np.isfinite(a)&(a-b<=wide)&(b>0); g=np.where(ok,f-(a+b)/2,0.); cs=np.r_[0,np.cumsum(g)]; cn=np.r_[0,np.cumsum(ok)]; lo=np.searchsorted(t,t-W); hi=np.searchsorted(t,t-skip,side="right"); hi=np.maximum(hi,lo); n=cn[hi]-cn[lo]; u=np.where(n>=nmin,(cs[hi]-cs[lo])/np.maximum(n,1),0.); B=A.copy(); B[:,2]=np.clip(f-lam*u,.001,.999); out[k]=B
    return out
if __name__=="__main__":
    tape.vols(); M=tape.load(); T=np.concatenate([v[:,0] for v in M.values()]); print(len(M),"markets",pd.to_datetime(T.min(),unit="s"),"-",pd.to_datetime(T.max(),unit="s"))
    def line(nm,P):
        if not len(P): return f"{nm}: -"
        g=P.groupby("T").raw.sum(); return f"{nm}: {P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+7.1f} = {100*P.raw.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f})"
    for lam,m,x in ((0.,.04,0.),(0.,.03,0.),(.5,.03,0.),(.5,.04,0.),(.7,.03,0.),(1.,.03,0.)):
        N=adjust(M,lam) if lam else M
        for late in (0,1):
            P=tapeseq.sim(N,m,x,20.,late); al=P.kind=="15m"; print(f"less {lam:.1f}, {100*m:.0f}c, {'next look' if late else 'at once  '} | "+" | ".join((line("hourly+",P[~al]),line("15m alts",P[al&(P.coin!='btc')]),line("15m btc",P[al&(P.coin=='btc')]))),flush=True)
