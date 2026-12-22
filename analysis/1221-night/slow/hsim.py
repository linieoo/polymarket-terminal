"""The slow value bot with a real hedge in the BTC/ETH perpetual: hedge only when the net exposure leaves a band, pay 0.04 % + 1 bp each time."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, pickle, os
from balsim import *
import vsim
STEP=300
def paths(P):
    """per buy: grid index start, value path, units path (coins per position)"""
    out={}
    for r in P[["market","yes","ts","coin","T","sh"]].itertuples():
        f=F[r.coin]; m=M.loc[r.market]; g0=int(np.ceil(r.ts/STEP)); g1=int(r.T//STEP); t=np.arange(g0,g1)*float(STEP); S=X[r.coin](t-1); e=1e-3
        v=sa.value(f,m,t,S,float(r.T)); d=(sa.value(f,m,t,S*(1+e),float(r.T))-sa.value(f,m,t,S*(1-e),float(r.T)))/(2*e*S)
        out[r.Index]=(g0,(v if r.yes else 1-v)*r.sh,(d if r.yes else -d)*r.sh)
    return out
def hedge(P,W,band=2.,fee=.0005,to=0.,every=1,scale=1.):
    lo=min(w[0] for w in W.values()); hi=int(P["T"].max()//STEP)+1; n=hi-lo; res={}; val=np.zeros(n+1); cash=np.zeros(n+1); hp=np.zeros(n+1); fees=np.zeros(n+1); turn=0.; ntr=0; netx=[]
    units={c:np.zeros(n+1) for c in ("btc","eth")}
    for r in P[["ts","T","coin","ret","sh","q"]].itertuples():
        g0,v,u=W[r.Index]; a=g0-lo; val[a:a+len(v)]+=v; units[r.coin][a:a+len(u)]+=u
        cost=r.q*r.sh; cash[a]-=cost; k=min(n,int(r.T//STEP)-lo); cash[k]+=cost+r.ret*r.sh
    for c in ("btc","eth"):
        t=(np.arange(n+1)+lo)*float(STEP); S=X[c](t-1); H=0.; U=units[c]
        for i in range(n):
            net=(U[i]+H)*S[i]*.01
            if i%every==0 and abs(net)>band:
                want=-U[i]*scale+np.sign(net)*to/(S[i]*.01); dH=want-H; fees[i]-=abs(dH)*S[i]*fee; turn+=abs(dH)*S[i]; ntr+=1; H=want
            netx.append(abs((U[i]+H)*S[i]*.01)); hp[i+1]+=H*(S[i+1]-S[i])
    eq=np.cumsum(cash)+val+np.cumsum(hp)+np.cumsum(fees); raw=np.cumsum(cash)+val; day=((np.arange(n+1)+lo)*STEP//86400).astype(int)
    d=pd.Series(eq).groupby(day).last().diff().dropna(); d0=pd.Series(raw).groupby(day).last().diff().dropna(); dd=lambda s:(s.cumsum().cummax().clip(lower=0)-s.cumsum()).max(); tt=lambda s:s.mean()/s.std()*len(s)**.5
    return dict(pnl=eq[-1],t=tt(d),dd=dd(d),raw=raw[-1],traw=tt(d0),ddraw=dd(d0),fees=fees.sum(),turn=turn,ntr=ntr,netx=np.mean(netx),worst=d.min(),days=len(d),d=d)
def rep(nm,P,W,**k):
    r=hedge(P,W,**k); wk=r["d"].groupby((r["d"].index-r["d"].index.min())//7).sum().round(0).astype(int).tolist()
    print(f"{nm} {k}: {len(P)} buys, unhedged {r['raw']:+.0f} (daily t {r['traw']:.1f}, DD {r['ddraw']:.0f}) -> hedged {r['pnl']:+.0f} ({100*r['pnl']/(20*len(P)):+.2f}% a buy, {r['pnl']/r['days']:+.2f}/day, daily t {r['t']:.1f}, DD {r['dd']:.0f}, worst day {r['worst']:.0f}), hedge fees {r['fees']:.0f}, {r['ntr']/r['days']:.1f} hedge trades a day, turnover {r['turn']/1e3:.0f}k, weeks {wk}",flush=True); return r
if __name__=="__main__":
    J={"base":(.02,.6,.95,24,168,1e9),"cap5":(.02,.6,.95,24,168,5.),"cap2":(.02,.6,.95,24,168,2.),"any4":(.04,.05,.95,24,168,1e9),"e3":(.03,.6,.95,24,168,1e9),"2-7d":(.02,.6,.95,48,168,1e9),"any2":(.02,.05,.95,24,168,1e9)}
    for k in sys.argv[1:]:
        P,used=vsim.run(*J[k]); P=P[(P["T"]<=min(X["btc"].end,X["eth"].end)-60)]; W=paths(P)
        for b in ((1.,3.) if k!="base" else (.5,1.,2.,4.,8.)): rep(k,P,W,band=b)
        if k=="base": rep(k,P,W,band=2.,to=1.); rep(k,P,W,band=1e9)
