"""Where do the leftovers of the calm rule cost money? tape, slower markets.  leftover.py"""
import numpy as np, pandas as pd, tape, tapeseq, tapeadj, endval, warnings; warnings.filterwarnings("ignore")
from tape import kind,end_of
tape.vols(); M={k:v for k,v in tape.load().items() if kind(k)[1] not in("5m","15m")}; W=endval.results(); E,_=endval.ends(M,"result",W)
for nm,lam,m,x in (("v17",0.,.04,-.01),("v22",.5,.02,-.01)):
    N=tapeadj.adjust(M,lam) if lam else M
    tapeseq.ENDS={}; a=tapeseq.sim(N,m,x,20.,0).set_index("slug"); tapeseq.ENDS=E; b=tapeseq.sim(N,m,x,20.,0).set_index("slug"); d=(b.free-a.free).sort_values(); print(nm,"leftovers at our price",round(a.free.sum(),1),"at the market's",round(b.free.sum(),1))
    for k,v in list(d[abs(d)>1].items())[:14]:
        A=M[k]; print(f"   {v:+6.1f} {k[-48:]:48s} known result {W.get(k)} | our last price {A[-1,2]:.2f}, book {A[-1,3]:.2f}/{A[-1,5]:.2f}, used {E.get(k,np.nan):.2f}, {(end_of(k)-A[-1,0])/60:.0f} min before the end")
