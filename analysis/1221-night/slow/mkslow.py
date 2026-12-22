"""Resting orders around our fair price in slow markets: filled only when a taker really paid a worse price than ours (price priority, no queue luck). Our quote is `delay` seconds old."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, fair, slowall
def tick(p): return np.where((p<.04)|(p>.96),.001,.01)
def quotes(T,F,X,delay,m):
    f=np.full(len(T),np.nan)
    for k,ix in T.groupby("market").indices.items():
        r=T.iloc[ix[0]]; t=T.ts.values[ix].astype(float)-delay; f[ix]=slowall.value(F,r,t,X(t-1),r["T"])
    fo=np.where(T.yes,f,1-f); q=fo+m; tk=tick(q); return fo,np.ceil(q/tk-1e-6)*tk
def run(T,F,X,delay,m,cap=200.,lmin=5,qlo=.01,qhi=.99,tie=False):
    fo,qo=quotes(T,F,X,delay,m); ok=(T.q.values>qo+1e-9)|(tie&(np.abs(T.q.values-qo)<1e-9)); ok&=(T.left.values>=lmin)&(qo>=qlo)&(qo<=qhi)&np.isfinite(qo); D=T[ok].copy(); D["qo"]=qo[ok]; D["fo"]=fo[ok]; D["mret"]=-(D.ret+D.feec)-(D.q-D.qo); D["mh"]=-(D.hret+D.feec)-(D.q-D.qo); D["ms"]=np.minimum(D["size"],cap/(1-D.qo)); return D
def line(D,nm,days):
    if len(D)<20: print(nm,len(D)); return
    d=D.groupby(pd.to_datetime(D["T"],unit="s").dt.date).apply(lambda v:pd.Series({"h":(v.mh*v.ms).sum(),"r":(v.mret*v.ms).sum()}),include_groups=False); t=lambda v:v.mean()/v.std()*len(v)**.5; c=(1-D.qo)*D.ms; reb=(.01*D.qo*(1-D.qo)*D.ms).sum()
    print(f"{nm:40s} fills {len(D):6d} shares/day {D.ms.sum()/days:8.0f} money/day ${c.sum()/days:7.0f} our price {np.average(1-D.qo,weights=D.ms):.3f} | hedged {100*(D.mh*D.ms).sum()/D.ms.sum():+.2f}c (t {t(d.h):+.1f}), raw {100*(D.mret*D.ms).sum()/D.ms.sum():+.2f}c (t {t(d.r):+.1f}) | per day hedged ${d.h.sum()/days:+.0f}, raw ${d.r.sum()/days:+.0f}")
if __name__=="__main__":
    kind,coin=sys.argv[1:3]; F=fair.Fair(slowall.SY[coin]); X=slowall.Spot(coin); T=pd.read_pickle(f"/home/user/audit/slow/J-{kind}-{coin}.pkl"); days=(T["T"].max()-T["T"].min())/86400+1
    for m in (.005,.01,.015,.02,.03,.05):
        for dl in (2,15,60) if m in(.01,.02) else (5,): D=run(T,F,X,dl,m); line(D,f"{kind} {coin} margin {100*m:.1f}c, quote {dl} s old",days)
    D=run(T,F,X,5,.015); print("margin 1.5c by our price"); 
    for a,b in ((.0,.05),(.05,.2),(.2,.5),(.5,.8),(.8,.95),(.95,1)): line(D[(1-D.qo>a)&(1-D.qo<=b)],f"  our price {a}-{b}",days)
    for a,b in ((5,60),(60,240),(240,1440),(1440,4320),(4320,1e6)): line(D[(D.left>=a)&(D.left<b)],f"  {a}-{b} min left",days)
