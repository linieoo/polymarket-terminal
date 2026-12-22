"""All slow markets: each trade with a fair price from Bitcoin/Ether to the second, and its result without the luck of direction (minute hedge on the model's delta)."""
import sys, os; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd, slowlib as s, fair, glob, time
SY={"btc":"BTCUSDT","eth":"ETHUSDT","sol":"SOLUSDT","xrp":"XRPUSDT"}; START="2026-10-31"
class Spot:
    def __init__(z,coin):
        d="/home/user/audit/d/"+("bin1s" if coin=="btc" else "bin1s_"+coin); P=sorted(glob.glob(d+"/2026-*.npy")); import datetime as dt
        P=[p for p in P if os.path.basename(p)>=START]; z.s0=int(dt.datetime.fromisoformat(os.path.basename(P[0])[:10]+"T00:00:00+00:00").timestamp()); x=np.concatenate([np.load(p) for p in P]).astype(float); i=np.where(np.isnan(x),0,np.arange(len(x))); x=x[np.maximum.accumulate(i)]; z.x=x; z.end=z.s0+len(x)
    def __call__(z,t): return z.x[np.clip(np.asarray(t).astype(np.int64)-z.s0,0,len(z.x)-1)]
def value(F,r,t,S,T):
    TT=np.full(len(t),T)
    if r.kind=="hit": return F.touch(t,TT,r.lo,bool(r.up),S)
    a=F.above(t,TT,r.lo,S) if r.lo>0 else np.ones(len(t)); b=F.above(t,TT,r.hi,S) if np.isfinite(r.hi) else 0.
    return a-b
def join(kind,coin,F,X,lag=2,cap=200.,pre=None):
    M=s.markets(); T=s.trades(kind,coin).join(M[["event","kind","lo","hi","up","t0","T","win","fee"]],on="market"); T=T[(T["T"]<=X.end)&(T.ts>X.s0+60)&(T.ts<T["T"]-60)&T.win.notna()].reset_index(drop=True); n=len(T); p=np.full(n,np.nan); h=np.zeros(n); dl=np.zeros(n); S=X(T.ts.values-lag); dead=np.zeros(n,bool)
    for m,ix in T.groupby("market").indices.items():
        r=T.iloc[ix[0]]; t=T.ts.values[ix].astype(float); End=r["T"]; n0=int((t.min()-F.t0)//60)+1; n1=int((End-F.t0)//60); i=np.arange(n0,n1); tm=F.t0+i*60.; Sm=X(tm-1); e=2e-4; touched=np.inf
        if kind=="hit":
            j0=int((max(r.t0,X.s0)-F.t0)//60)+(0 if r.t0%60<20 else 1); j=np.arange(j0,min(n1,len(F.hi))); c=(F.hi[j]>=np.log(r.lo)) if r.up else (F.lo[j]<=np.log(r.lo)); k=np.nonzero(c)[0]; touched=F.t0+j[k[0]]*60. if len(k) else np.inf; dead[ix]=t>=touched
        if len(i)==0: p[ix]=value(F,r,t,S[ix],End); continue
        d=(value(F,r,tm,Sm*(1+e),End)-value(F,r,tm,Sm*(1-e),End))/(2*e*Sm); d=np.where(tm>touched,0.,d); S1=np.r_[Sm[1:],X(End-1)]
        if np.isfinite(touched): q=int(np.searchsorted(tm,touched,side="right"))-1; S1[q]=r.lo if 0<=q<len(S1) else S1[q]      # the hedge ends at the strike
        g=np.r_[np.cumsum((d*(S1-Sm))[::-1])[::-1],0.]; k=np.clip(((t-F.t0)//60).astype(int)+1-n0,0,len(g)-1); s0=S[ix]; p[ix]=value(F,r,t,s0,End); d0=(value(F,r,t,s0*(1+e),End)-value(F,r,t,s0*(1-e),End))/(2*e*s0); dl[ix]=d0*s0*.01; nxt=np.where(k<len(Sm),np.r_[Sm,X(End-1)][np.minimum(k,len(Sm))],X(End-1)); h[ix]=np.where(t>=touched,0,d0*(nxt-s0))+g[k]
    T["yes"]=(T.outcome=="Yes")==(T.side=="BUY") if kind not in("hourly","4h","daily") else (T.outcome=="Up")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price); T["pyes"]=p; T["dl"]=dl; T["f"]=np.where(T.yes,p,1-p); T["won"]=np.where(T.yes,T.win,1-T.win); T["feec"]=.01*T.q*(1-T.q); T["edge"]=T.f-T.q-T.feec; T["ret"]=T.won-T.q-T.feec; T["hret"]=T.ret-np.where(T.yes,h,-h); T["sz"]=np.minimum(T["size"],cap/np.maximum(T.q,.01)); T["left"]=(T["T"]-T.ts)/60; T["dead"]=dead; T["S"]=S; T["coin"]=coin
    return T[~T.dead].reset_index(drop=True)
if __name__=="__main__":
    kind,coin=sys.argv[1:3]; t0=time.time(); F=fair.Fair(SY[coin]); X=Spot(coin); T=join(kind,coin,F,X); T.to_pickle(f"/home/user/audit/slow/J-{kind}-{coin}.pkl"); print(kind,coin,len(T),"trades",T.market.nunique(),"markets, sd raw",T.ret.std().round(3),"hedged",T.hret.std().round(3),round(time.time()-t0,1),"s")
