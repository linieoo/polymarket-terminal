"""Slow bots that also ask what the good and bad wallets bought in the last 24 h (older than 5 min): exact replay with $1,000, direction limit"""
import sys, io, contextlib; import numpy as np, pandas as pd, vsim as v, wslow5b as w
from vsim import delta
A=w.A; rt=A.rt.values; A["G"]=w.flow(np.where(rt>1.5,1.,0),24,300); A["B"]=w.flow(np.where(rt<-1,1.,0),24,300)
def run(emin=.01,qlo=.5,qhi=.98,hmin=6,hmax=168,cap=2.,usd=20.,endcap=160.,bank=1000.,g=50,b=50,mask=None):
    k=(A.edge>=emin)&(A.edge<.15)&(A.q>=qlo)&(A.q<=qhi)&(A.lefth>=hmin)&(A.lefth<=hmax)&(A.usd>=5)
    if g is not None: k&=(A.G>g)&(A.B<=b)
    if mask is not None: k&=mask
    Y=A[k].sort_values("ts"); cash=bank; done=set(); opn=[]; keep=[]; used=[]
    for r in Y[["market","yes","ts","coin","T","q","ret"]].itertuples():
        for o in [o for o in opn if o[4]<=r.ts-300]: cash+=o[5]; opn.remove(o)
        if r.market in done or cash<usd: continue
        if sum(usd for o in opn if o[0]==r.coin and o[4]==r.T)+usd>endcap: continue
        n0=sum(delta(o[0],o[1],o[2],r.ts)*o[3] for o in opn if o[0]==r.coin and o[4]>r.ts+60); d=delta(r.coin,r.market,r.yes,r.ts)*usd/r.q
        if abs(n0+d)>cap and abs(n0+d)>=abs(n0): continue
        done.add(r.market); cash-=usd; opn.append((r.coin,r.market,r.yes,usd/r.q,r.T,usd+r.ret*usd/r.q)); keep.append(r.Index); used.append(sum(usd for o in opn))
    P=Y.loc[keep].copy(); P["sh"]=usd/P.q; P["p1"]=P.ret*P.sh; P["h1"]=P.hret*P.sh; return P,used,usd
def show(nm,P,used,usd):
    g=P.groupby("T").p1.sum(); h=P.groupby("T").h1.sum(); days=(P.ts.max()-P.ts.min())/86400; m=P["T"]<1795478400; dd=(g.cumsum().cummax()-g.cumsum()).max(); print(f"{nm:44s}: {len(P):4d} buys q {P.q.mean():.2f}, in use ${np.mean(used):.0f} | money {P.p1.sum():+.0f} ({100*P.p1.sum()/(usd*len(P)):+.1f}% a buy, t {g.mean()/g.std()*len(g)**.5:.1f}, max fall {dd:.0f}, Nov {P.p1[m].sum():+.0f} Dec {P.p1[~m].sum():+.0f}) | direction-free {P.h1.sum():+.0f} ({100*P.h1.sum()/(usd*len(P)):+.1f}%, t {h.mean()/h.std()*len(h)**.5:.1f}) = {P.h1.sum()/days:+.2f}/day")
if __name__=="__main__":
    show("our edge alone >=2c, .6-.95, 48-168h (v1)",*run(.02,.6,.95,48,168,g=None)); show("our edge alone >=1c, .5-.98, 6-168h",*run(.01,g=None))
    for e in (0,.01,.02): show(f"+ good wallets, edge>={e}",*run(e))
    show("+ good wallets, edge>=1c, 24-168h",*run(.01,hmin=24)); show("+ good wallets, edge>=1c, limit 1",*run(.01,cap=1.)); show("+ good wallets, edge>=1c, no limit",*run(.01,cap=1e9)); show("+ good wallets, edge>=1c, .5-.95",*run(.01,qhi=.95)); show("+ good wallets, edge>=1c, .1-.98",*run(.01,qlo=.1)); show("+ good wallets, $40 a buy, limit 4, 320 an end",*run(.01,usd=40.,cap=4.,endcap=320.))
