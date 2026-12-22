"""Whose price is better near the end, ours or the middle of the book? Every look of the tape, markets with a known result. lastmin.py"""
import sys, numpy as np, pandas as pd, tape, endval, lastfix, warnings; warnings.filterwarnings("ignore")
from tape import kind,end_of
tape.vols(); M=lastfix.fix(tape.load()); W=endval.results(sys.argv[1:] or None); R=[]
for k,A in M.items():
    if k not in W: continue
    T=end_of(k)
    if A[-1,0]<T-300: continue
    co,kd=kind(k); left=(T-A[:,0])/60; b,a=A[:,3],A[:,5]; ok=np.isfinite(b)&np.isfinite(a)&(b>0)&(a-b<=.08); m=(a+b)/2
    for lo,hi in ((1,2),(2,3),(3,5),(5,10),(10,15),(15,30),(30,60)):
        z=ok&(left>=lo)&(left<hi)
        if z.sum()<3: continue
        f,g=np.clip(A[z,2],.005,.995),np.clip(m[z],.005,.995); w=W[k]; ll=lambda p:-(w*np.log(p)+(1-w)*np.log(1-p)); un=((g>.05)&(g<.95)).mean(); R.append((k,co,kd,T,f"{lo}-{hi}",lo,ll(f).mean(),ll(g).mean(),((f-g)*(w-(f+g)/2)).mean(),un,np.abs(f-g).mean()))
D=pd.DataFrame(R,columns=["slug","coin","kind","T","left","lo","ours","book","d","open","gap"])
D["grp"]=np.where(D.kind.isin(["5m"]),"5m",np.where(D.kind=="15m","15m",np.where(D.kind=="strikes","hourly strikes",np.where(D.kind=="1h","hourly windows","4h, daily, noon"))))
for g,x in D.groupby("grp"):
    print(g)
    for (lo,l),y in x.groupby(["lo","left"]):
        y=y[y.open>.2]
        if len(y)<6: continue
        e=(y.ours-y.book); s=e.groupby(y["T"]).agg(["sum","size"]); t=e.mean()/max(np.sqrt(((s["sum"]-s["size"]*e.mean())**2).sum())/len(e),1e-9); print(f"   {l:>6s} min left: {len(y):3d} markets | log loss ours {y.ours.mean():.3f}, book {y.book.mean():.3f}, ours worse by {e.mean():+.3f} (t {t:+.1f}) | usual distance {100*y.gap.mean():.1f}c")
