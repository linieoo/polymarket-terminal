"""BTC 'above K at noon New York' markets: every trade since 1 Nov against the fair price from volatility; results by day."""
import sys; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd, slowlib as s, fair, glob
from volm import load
def spot1s():
    p=sorted(glob.glob("/home/user/audit/d/b90*.np*")); return p
M=s.markets(); T=s.trades("above","btc").join(M[["event","lo","hi","T","win","fee"]],on="market"); F=fair.Fair("BTCUSDT"); x=load("BTCUSDT")
# which candle settles: closes at 17:00 (minute 16:59) or minute 17:00
A=M[(M.kind=="above")&(M.coin=="btc")]; i=((A["T"]-x[0,0])//60).astype(int); ok=i<len(x)
for nm,j in (("candle 11:59-12:00",i-1),("candle 12:00-12:01",i)): c=x[np.clip(j,0,len(x)-1),4]; w=(c>A.lo).astype(float); print(nm,"agrees with the result in",(w[ok]==A.win[ok]).mean().round(4),"of",ok.sum(),"| near misses",int((w[ok]!=A.win[ok]).sum()))
T["left"]=(T["T"]-T.ts)/60; T=T[(T.left>2)&(T.ts<x[-1,0]-60)]; T["p"]=F.above(T.ts.values,T["T"].values,T.lo.values)
buyyes=((T.outcome=="Yes")==(T.side=="BUY")).values; T["yes"]=buyyes; T["q"]=np.where((T.side=="BUY"),T.price,1-T.price); T["f"]=np.where(buyyes,T.p,1-T.p); T["won"]=np.where(buyyes,T.win,1-T.win); T["feec"]=.01*T.q*(1-T.q); T["edge"]=T.f-T.q-T.feec; T["ret"]=T.won-T.q-T.feec; T["usd"]=T.q*T["size"]; T["sz"]=np.minimum(T["size"],200/T.q)
T.to_pickle("/home/user/audit/slow/ab_T.pkl")
def tab(g,X,w="sz"):
    def f(v):
        d=(v.ret*v[w]).groupby(v.event).sum(); return pd.Series({"trades":len(v),"$k":(v.q*v[w]).sum()/1e3,"q":np.average(v.q,weights=v[w]),"fair":np.average(v.f,weights=v[w]),"won":np.average(v.won,weights=v[w]),"c/share":100*(v.ret*v[w]).sum()/v[w].sum(),"ret%":100*(v.ret*v[w]).sum()/(v.q*v[w]).sum(),"days":len(d),"t":d.mean()/d.std()*len(d)**.5 if len(d)>2 else 0})
    return X.groupby(g,observed=True).apply(f,include_groups=False).round(3).to_string()
print("all takers",len(T)); print(tab(pd.cut(T.edge,[-1,-.2,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,.2,1]),T))
print("by time left, edge>2c"); X=T[T.edge>.02]; print(tab(pd.cut(X.left,[0,15,60,240,720,1440,2880,5760,20000]),X)); print("by price, edge>2c"); print(tab(pd.cut(X.q,[0,.05,.1,.2,.4,.6,.8,.9,.95,1]),X)); print("yes/no, edge>2c"); print(tab(X.yes,X)); print("by price, everybody"); print(tab(pd.cut(T.q,[0,.02,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]),T))
