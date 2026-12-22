"""The planned slow bots exactly as slow.py trades them ($1,000 each, $20 a buy, caps), on real trades since 1 Nov."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd
from balsim import *
from collections import defaultdict
A=pd.concat([pd.read_pickle(f"J-{k}.pkl") for k in ("above-btc","above-eth","between-btc","between-eth")]).reset_index(drop=True)
def run(emin,qlo,qhi,hmin,hmax,cap=5.,usd=20.,endcap=160.,bank=1000.):
    Y=A[(A.edge>=emin)&(A.q>=qlo)&(A.q<=qhi)&(A.left>=hmin*60)&(A.left<=hmax*60)&(A["size"]*A.q>=5)].sort_values("ts")
    cash=bank; done=set(); opn=[]; keep=[]; used=[]
    for r in Y[["market","yes","ts","coin","T","q","ret"]].itertuples():
        for o in [o for o in opn if o[4]<=r.ts-300]: cash+=o[5]; opn.remove(o)
        if r.market in done or cash<usd: continue
        if sum(usd for o in opn if o[0]==r.coin and o[4]==r.T)+usd>endcap: continue
        n0=sum(delta(o[0],o[1],o[2],r.ts)*o[3] for o in opn if o[0]==r.coin and o[4]>r.ts+60); d=delta(r.coin,r.market,r.yes,r.ts)*usd/r.q
        if abs(n0+d)>cap and abs(n0+d)>=abs(n0): continue
        done.add(r.market); cash-=usd; opn.append((r.coin,r.market,r.yes,usd/r.q,r.T,usd+r.ret*usd/r.q)); keep.append(r.Index); used.append(sum(usd for o in opn))
    P=Y.loc[keep].copy(); P["sh"]=usd/P.q; P["pnl"]=P.ret*P.sh; P["hpnl"]=P.hret*P.sh; return P,used
def show(nm,P,used):
    g=P.groupby("T").pnl.sum(); h=P.groupby("T").hpnl.sum(); days=(P.ts.max()-P.ts.min())/86400; half=P.ts<P.ts.median(); eq=P.sort_values("T").groupby("T").pnl.sum().cumsum(); dd=(eq.cummax()-eq).max()
    wk=((P["T"]-P["T"].min())//(7*86400)).astype(int)
    print(f"{nm}: {len(P)} buys, {days:.0f} days, avg price {P.q.mean():.3f}, in use {np.mean(used):.0f}; pnl {P.pnl.sum():+.0f} ({100*P.pnl.sum()/(20*len(P)):+.2f}% a buy, t {g.mean()/g.std()*len(g)**.5:.1f}, {P.pnl.sum()/days:+.2f}/day, max DD {dd:.0f}), hedged {P.hpnl.sum():+.0f} ({100*P.hpnl.sum()/(20*len(P)):+.2f}%, t {h.mean()/h.std()*len(h)**.5:.1f}); halves {P.pnl[half].sum():+.0f}/{P.pnl[~half].sum():+.0f}; weeks",P.groupby(wk).pnl.sum().round(0).astype(int).tolist(),"by",{k[0]+"-"+k[1]:int(v) for k,v in P.groupby(["kind","coin"]).pnl.sum().items()},flush=True)
J={"v1":(.02,.6,.95,48,168),"v1 cap2":(.02,.6,.95,48,168,2.),"v1 cap10":(.02,.6,.95,48,168,10.),"v3":(.04,.05,.95,48,168),"v4":(.03,.6,.95,24,72),"v1 nocap":(.02,.6,.95,48,168,1e9),"v5 1-7d":(.02,.6,.95,24,168),"v1 e3":(.03,.6,.95,48,168),"v1 e1":(.01,.6,.95,48,168),"e3 cap2":(.03,.6,.95,48,168,2.),"e3 1-7d cap2":(.03,.6,.95,24,168,2.),"e2 1-7d cap2":(.02,.6,.95,24,168,2.),"e4 any cap2":(.04,.05,.95,48,168,2.),"e3 cap1":(.03,.6,.95,48,168,1.),"e4 cap2":(.04,.6,.95,48,168,2.),"v1 60-80":(.02,.6,.8,48,168)}
if __name__=="__main__":
    for k in sys.argv[1:]: show(k,*run(*J[k]))
