"""Where do far-ahead trades pay? hedged result per $ by gap, for our plain price and with the usual gap (last W minutes) taken out.  far2.py KIND COIN"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, adjb, warnings; warnings.filterwarnings("ignore")
kind,coin=sys.argv[1:3]; A=pd.read_pickle(f"far/{kind}-{coin}.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); q=A.q.values; fee=A.fee.fillna(.01).values*q*(1-q); f=A.f.values; out=[f"== {kind} {coin}, {len(A)} trades"]
def row(nm,e,w,ok=None):
    ok=np.ones(len(A),bool) if ok is None else ok; r=[]
    for lo,hi in ((-9,-.03),(-.03,-.01),(-.01,.01),(.01,.02),(.02,.03),(.03,.05),(.05,.08),(.08,9)):
        z=ok&(e>=lo)&(e<hi)&(q>=.08)&(q<=.95)&w
        if z.sum()<30: r.append(f"{z.sum():5d}      -     "); continue
        sz=np.minimum(A["size"].values[z]*q[z],50.); h=A.hret.values[z]/q[z]; ev=pd.Series(sz*h).groupby(A.event.values[z]).sum(); r.append(f"{z.sum():5d} {100*(sz*h).sum()/sz.sum():+5.1f}% t{ev.sum()/((ev**2).sum())**.5:+4.1f}")
    return f"{nm:22s} "+" | ".join(r)
H=A.left.values/60
for a,b in ((2,6),(6,12),(12,24),(24,48),(48,170)):
    w=(H>=a)&(H<b)
    if w.sum()<500: continue
    out.append(f"-- {a}-{b} h before the end, ${(q*A['size'].values)[w].sum()/51:,.0f} a day"); out.append(row("our price",f-q-fee,w))
    for W in (600,3600,4*3600):
        g=adjb.base(A,W=W,skip=3,nmin=3); out.append(row(f"less usual {W//60} min",f-g-q-fee,w,np.isfinite(g)))
print("\n".join(out))
