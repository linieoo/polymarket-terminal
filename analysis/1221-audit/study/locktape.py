"""The safe rule (g bots) on the tapes: exact delay, real depth. p is set to ~1 where z passes, so the taker buys the leader up to the limit."""
import sys, time, numpy as np, pandas as pd
import fair01
from jump import taker
from mkr import loadw, order_ok, per
def run(W, zmin=2., lo=.90, hi=.99, a=20, b=120, d=145, usd=50., maxb=1, cool=2000, agree=None):
    rows=[]
    for s,(recv,ts,kd,px,sz) in W.items():
        o=fair01.fair(s,s+5,s+298)
        if o is None or recv[0]>(s+5)*1000 or recv[-1]<(s+290)*1000: continue
        tg,p,z,sd,lead=o; left=s+300-tg/1000; ok=(left>=a)&(left<=b)&(np.abs(z)>=zmin); pp=np.where(ok,np.where(z>0,.9999,.0001),np.nan)
        r=taker(recv.astype(np.int64),order_ok(ts).astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,pp,d,.0,.0,usd,maxb,cool,lo,hi,0.,0)
        if len(r): i=np.searchsorted(tg,r[:,0]); rows.append(np.column_stack([np.full(len(r),s),r,np.full(len(r),float(fair01.O5.final[s]>=fair01.O5.k[s])),z[i],left[i]]))
    X=pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0,13)),columns=["start","ts","side","ask","lim","px","sh","q","arr","g","up","z","left"])
    X["won"]=np.where(X.side==0,X.up,1-X.up); X["cost"]=X.px*X.sh; X["pnl"]=(X.won-X.px-.05*X.px*(1-X.px))*X.sh; X["per"]=[per(s) for s in X.start]
    return X
def summ(X,nm,nw):
    f=X[X.sh>0]; g=f.groupby("start").pnl.sum(); r=f.pnl/f.cost
    s=f"{nm:36s} signals in {X.start.nunique()}/{nw} windows, filled {len(f)}, lost {int((g<0).sum())}, shown {X.ask.mean():.4f} paid {f.px.mean():.4f}, $/buy {f.cost.mean():.0f}, pnl {f.pnl.sum():+.1f} = {100*f.pnl.sum()/max(1,f.cost.sum()):+.2f}%"
    for p in ("P0","P1","P2"):
        k=f.per==p
        if k.any(): s+=f" | {p} {k.sum()}w {100*f.pnl[k].sum()/f.cost[k].sum():+.2f}%"
    print(s,flush=True)
if __name__=="__main__":
    t0=time.time(); W=loadw(); nw=len(W)
    for zmin,lo,hi,a,b in ((2,.90,.99,20,120),(2,.90,.99,10,240),(1.75,.90,.98,20,240),(1.25,.60,.90,15,240),(1.5,.60,.90,15,240)):
        for usd in (50.,250.,1000.):
            summ(run(W,zmin,lo,hi,a,b,145,usd),f"z{zmin} {lo}-{hi} {a}-{b}s ${usd:.0f}",nw)
    print(round(time.time()-t0,1),"s")
