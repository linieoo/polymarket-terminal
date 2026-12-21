"""Resting bids on the locked winner: how deep below the market, how long, how big."""
import sys, time, numpy as np, pandas as pd
from mkr import loadw, run, summ, f_lock
from mkimb import seen
C={}
def cap_mid(W, delta):
    """new bids at most `delta` below the leader's mid"""
    def fn(s, tg, w):
        k=(s,len(tg))
        if k not in C:
            recv,ts,kd,px,sz=w; q=seen(recv.astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,5); C[k]=q[:,0]
        m=C[k]; lead=np.maximum(m,1-m)
        return np.where(np.isfinite(lead),np.floor((lead-delta)*1000+1e-6),1).astype(np.int64)
    return fn
def rep(R,V,nm):
    summ(R,V,nm)
    if len(R):
        w=R.assign(px=np.where(R.side==0,R.p,1-R.p)); g=w.groupby("start"); v=g.pnl.sum(); cost=(w.px*w.sh).groupby(w.start).sum()
        print(f"     price {(w.px*w.sh).sum()/w.sh.sum():.4f}  filled in {w.start.nunique()} windows, lost {int((v<0).sum())}, worst {v.min():.0f}, median shares {g.sh.sum().median():.0f}, $ per filled window {cost.mean():.0f}, return on cost {100*v.sum()/cost.sum():+.2f}%",flush=True)
if __name__=="__main__":
    t0=time.time(); W=loadw(); ks=sorted(W); a,b=int(sys.argv[1]),int(sys.argv[2]); W={s:W[s] for s in ks[a::b]}
    for z0,zc,lo_,hi_ in ((2,1,5,240),(2,1.5,5,240),(1.75,1,5,240)):
        for delta in (0.,.01,.02,.03):
            R,V=run(W,f_lock(z0,zc,lo_,hi_),lat_new=45,lat_can=45,h=.0075,h_cancel=0,nlev=1,size=50,max_inv=200,lo=10,hi=990,xd=-1,capfn=None if delta==0 else cap_mid(W,delta))
            rep(R,V,f"z{z0}/{zc} {lo_}-{hi_}s mid-{delta}")
    print(round(time.time()-t0,1),"s")
