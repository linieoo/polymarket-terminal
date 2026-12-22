"""Up/Down windows of any length and coin from the hist3/hist4 files: h (hourly, before 18 Nov, Binance candle), u (hourly since), f (4-hour, before), d (daily, before, Binance minute close at noon), e (daily since).   win.py TASK COIN"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, vexit, warnings; warnings.filterwarnings("ignore")
import datetime as dt; from zoneinfo import ZoneInfo
from oos import CUT,winner; from vsize import buys
NY=ZoneInfo("America/New_York")
def table(task,coin,lags=(1,3,5)):
    M,T=hist.load(task,coin); G=hist.Fix(coin,CUT[coin]); X=G.X; M["win"]=M.prices.map(winner); st=M["T"]-{"h":3600,"u":3600,"f":14400}.get(task,86400)
    if task in "de": st=pd.Series([int((dt.datetime.fromtimestamp(t,NY)-dt.timedelta(days=1)).replace(hour=12).timestamp()) for t in M["T"]],index=M.index)
    M=M[(M["T"]<=X.end-60)&(st>X.s0+200)&M.win.notna()]; st=st[M.index]; A=lambda t:np.mean([X(t-k) for k in range(1,61)],axis=0); w=M.win>0; T1=M["T"].values
    D={"spot":(X(st.values-1),X(T1-1)),"avg60":(A(st.values),A(T1)),"minute close":(X(st.values+59),X(T1+59))}; ag={k:round(((e>=s)==w.values).mean(),4) for k,(s,e) in D.items()}; best={"h":"spot","u":"avg60","e":"avg60","d":"minute close"}.get(task,max(ag,key=ag.get)); print("==",task,coin,len(M),"windows",dt.datetime.utcfromtimestamp(T1.min()).date(),dt.datetime.utcfromtimestamp(T1.max()).date(),"winner agrees:",ag,"used:",best,"trades",len(T))
    M["lo"]=D[best][0]; M["hi"]=np.inf; M2=M[["lo","hi","T","win"]].copy(); M2["T"]=(M2["T"]+{"avg60":-40,"minute close":59,"spot":0}[best]).astype(int); T=T[T.market.isin(M.index)]; T=T.assign(yes=(T.outcome=="Up")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-180)&(T.ts>T["T"]-{"h":3400,"u":3400}.get(task,10900))]
    R=[]
    for lag in lags: J=hist.join(G,M2,T[["market","ts","yes","q","size"]],lag); J["T"]=J["T"].astype(int); R.append(J)
    return R
def rules(A5,task,lags=(1,3,5)):
    l0,l1,gap=(4,50,300) if task in "hu" else (8,180,300) if task=="f" else (15,175,600)
    for nm,k in {"either .3-.9 4c":dict(q0=.3,q1=.9,m=.04),"either 3c":dict(q0=.3,q1=.9,m=.03),"either 6c":dict(q0=.3,q1=.9,m=.06),"fav 3c":dict(q0=.5,q1=.98,m=.03)}.items():
        for ag,A in zip(lags,A5):
            P=buys(A,gap=gap,nmax=5,l0=l0,l1=l1,**k)
            if len(P)<25: print(f"{nm:16s} {ag} s: {len(P)} buys"); continue
            print(f"{nm:16s} price {ag} s old: sold",vexit.ev([vexit.sell(A,P,0.,nxt=2,minl=1.)]),"| held free",vexit.ev([vexit.sell(A,P,9,nxt=0)]).split("free")[1].split("|")[0],flush=True)
    A=A5[1]; r=vexit.sell(A,buys(A,gap=gap,nmax=5,l0=l0,l1=l1,q0=.3,q1=.9,m=.04),0.,nxt=2,minl=1.); y=r.pnl/r.q; x=r.h/r.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; mo=pd.to_datetime(r["T"],unit="s").dt.month; g=A[(A.edge>=.04)&(A.q>=.3)&(A.q<=.9)&(A.left>=l0)&(A.left<=l1)]; print("  by month",{int(k):f"{100*v.mean():+.1f}% ({len(v)})" for k,v in (y-b*x).groupby(mo)},"takers at such prices $",round((g.q*g["size"]).sum()/((A["T"].max()-A["T"].min())/86400)),"a day")
if __name__=="__main__":
    t,c=sys.argv[1:3]; A5=table(t,c); pd.to_pickle(A5,f"win-{t}-{c}.pkl"); rules(A5,t)
