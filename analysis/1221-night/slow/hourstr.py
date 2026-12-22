"""Strikes at every full hour ("Bitcoin above 45,800 on December 21, 10PM ET?", settled on Binance's 1 h candle close, open for about two hours).  hourstr.py btc|eth"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import re, numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from oos import CUT,winner,avg; import vexit; from vsize import buys
def load(coin):
    M,T=hist.load("s",coin); G=hist.Fix(coin,CUT[coin]); M["lo"]=[float((re.search(r"above \$?([\d,.]+?),? on",q or "") or [0,"nan"])[1].replace(",","")) for q in M.question]; M["hi"]=np.inf; M["win"]=M.prices.map(winner); ok=M.lo.notna()&M.win.notna()&(M["T"]<=G.X.end)&(M["T"]>G.X.s0+20000)
    S=G.X(M["T"]-1); agree=((S>M.lo)==(M.win>0))[ok]; print(coin,"hourly strike markets",ok.sum(),"of",len(M),"days",round((M["T"].max()-M["T"].min())/86400+.04,1),"winner agrees",round(agree.mean(),4),"trades",len(T),"$ a day",round((T.price*T["size"]).sum()/((M["T"].max()-M["T"].min())/86400+.04)))
    M=M[ok]; T=T[T.market.isin(M.index)]; T=T.assign(yes=(T.outcome=="Yes")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-60)&(T.ts>T["T"]-7500)]; return G,M,T[["market","ts","yes","q","size"]]
def rules(A5,nm):
    print(nm,"held, one buy, favourites:"); [print(f"   4-110 min .6-.98 {m}:",avg(A5,4,110,.6,.98,m)) for m in (.02,.03)]; print("   either side .3-.95 4c:",avg(A5,4,110,.3,.95,.04)); print("   4-50 min .5-.98 3c:",avg(A5,4,50,.5,.98,.03),"\n   50-120 min .5-.98 3c:",avg(A5,50,120,.5,.98,.03))
    for rn,k in {"either .3-.95 4c 5 buys/5 min":dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.04),"either .3-.95 3c":dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.03),"either .3-.95 6c":dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.06),"4c, 4-50 min":dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.95,m=.04),"4c, 50-120 min":dict(gap=300,nmax=5,l0=50,l1=120,q0=.3,q1=.95,m=.04)}.items():
        for ag,i in ((1,1),(3,3),(5,4)):
            for en,(d,nx) in {"sold at fair":(0.,2),"held":(9,0)}.items(): print(f"   {rn:30s} price {ag} s old, {en:12s}",vexit.ev([vexit.sell(A5[i],buys(A5[i],**k),d,nxt=nx,minl=1.)]),flush=True)
if __name__=="__main__":
    c=sys.argv[1]; G,M,T=load(c); M["T"]=M["T"].astype(int); A5=[hist.join(G,M[["lo","hi","T","win"]],T,lag) for lag in (0,1,2,3,5)]; A5=[a.assign(**{"T":a["T"].astype(int)}) for a in A5]; pd.to_pickle(A5,f"hs-{c}.pkl"); rules(A5,c)
    C=A5[1]; g=C[(C.edge>=.04)&(C.q>=.3)&(C.q<=.95)&(C.left>=4)]; d=(M["T"].max()-M["T"].min())/86400; print("takers' money at 4c+ gaps: $",round((g.q*g["size"]).sum()/d),"a day,",round(len(g)/d),"trades")
