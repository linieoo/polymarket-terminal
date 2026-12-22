"""Exact replay of slow bots that want both our fair price and the neighbours' price to agree"""
import sys; import numpy as np, pandas as pd; from vsim import delta
A=pd.read_pickle("smile.pkl"); A["lefth"]=(A["T"]-A.ts)/3600
def run(e1,e2,qlo,qhi,hmin,hmax,cap=2.,usd=20.,endcap=160.,bank=1000.):
    k=(A.edge>=e1)&(A.edge<.15)&(A.q>=qlo)&(A.q<=qhi)&(A.lefth>=hmin)&(A.lefth<=hmax)&(A.usd>=5)
    if e2>-1: k&=(A.edges>=e2)&(A.edges<.15)
    Y=A[k].sort_values("ts"); cash=bank; done=set(); opn=[]; keep=[]; used=[]
    for r in Y[["market","yes","ts","coin","T","q","ret"]].itertuples():
        if r.market in done: continue
        for o in [o for o in opn if o[4]<=r.ts-300]: cash+=o[5]; opn.remove(o)
        if cash<usd or sum(usd for o in opn if o[0]==r.coin and o[4]==r.T)+usd>endcap: continue
        n0=sum(delta(o[0],o[1],o[2],r.ts)*o[3] for o in opn if o[0]==r.coin and o[4]>r.ts+60); d=delta(r.coin,r.market,r.yes,r.ts)*usd/r.q
        if abs(n0+d)>cap and abs(n0+d)>=abs(n0): continue
        done.add(r.market); cash-=usd; opn.append((r.coin,r.market,r.yes,usd/r.q,r.T,usd+r.ret*usd/r.q)); keep.append(r.Index); used.append(sum(usd for o in opn))
    P=Y.loc[keep].copy(); P["sh"]=usd/P.q; P["p1"]=P.ret*P.sh; P["h1"]=P.hret*P.sh; g=P.groupby("T").p1.sum(); h=P.groupby("T").h1.sum(); days=(P.ts.max()-P.ts.min())/86400; m=P["T"]<1795478400; dd=(g.cumsum().cummax()-g.cumsum()).max()
    return f"{len(P):4d} buys q {P.q.mean():.2f}, in use ${np.mean(used):.0f} | money {P.p1.sum():+.0f} ({100*P.p1.sum()/(usd*len(P)):+.1f}% a buy, t {g.mean()/g.std()*len(g)**.5:.1f}, max fall {dd:.0f}, Nov {P.p1[m].sum():+.0f} Dec {P.p1[~m].sum():+.0f}) | direction-free {P.h1.sum():+.0f} ({100*P.h1.sum()/(usd*len(P)):+.1f}%, t {h.mean()/h.std()*len(h)**.5:.1f}, Nov {P.h1[m].sum():+.0f} Dec {P.h1[~m].sum():+.0f}) = {P.h1.sum()/days:+.2f}/day"
R={"v1":(.02,-1,.6,.95,48,168),"v1+n1":(.02,.01,.6,.95,48,168),"v1+n2":(.02,.02,.6,.95,48,168),"wide+n1":(.02,.01,.1,.98,12,168),"wide+n2":(.02,.02,.1,.98,12,168),"fav+n1 12h":(.02,.01,.5,.98,12,168),"dog+n1":(.02,.01,.1,.5,12,168),"1c+n1 wide":(.01,.01,.1,.98,12,168)}
print(f"{sys.argv[1]:12s}",run(*R[sys.argv[1]]),flush=True)
