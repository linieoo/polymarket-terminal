"""How much of each rule's gain needs a price that is as fresh as the trade? The same trades judged with a Bitcoin price 0-30 s older than the trade."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, slope, warnings; warnings.filterwarnings("ignore")
which=sys.argv[1]
def rule(A,l0,l1,q0,q1,m,nm):
    X=A[(A.edge>=m)&(A.edge<.15)&(A.q>=q0)&(A.q<=q1)&(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)]; P=hist.pick(X,0); slope.ab(P,nm) if len(P)>10 else print(nm,len(P)); return P
if which=="1h":
    G=hist.Fix("btc"); T=pd.read_pickle("/home/user/audit/hr/M-1h-btc.pkl"); F=G.F; t=T.ts.values.astype(float); h=np.maximum((T.end.values-40.-t)/60,1/3); x=np.where(T.buyup,T.z,-T.z)*np.sqrt(F.var(F.idx(t),h)); M5=pd.read_pickle("/home/user/audit/hr/M5.pkl")
    for lg in (0,1): 
        kb=G.X(t-lg)*np.exp(-x); g=pd.Series(kb).groupby(T.start.values); print("K scatter within a window (bp) if z used the price at ts -",lg,":",round(float((g.transform(lambda v:(v/v.median()-1)*1e4)).abs().median()),3))
    kb=G.X(t-1)*np.exp(-x); W=T.assign(kb=kb).groupby("start").agg(lo=("kb","median"),T=("end","first"),up=("up","first")); W["hi"]=np.inf; W["win"]=W.up.astype(float); W.index=[f"{i}" for i in W.index]; Y=T[(T.left<=3000)&(T.left>=240)].assign(market=lambda d:d.start.astype(str),yes=lambda d:d.buyup.astype(bool))[["market","ts","yes","q","size"]]
    for lag in (0,1,2,3,5,10,30): A=hist.join(G,W,Y,lag); A["T"]=A["T"].astype(int); rule(A,7,50,.5,.98,.02,f"BTC hourly, 2c, price as of ts-{lag}"); rule(A,7,50,.5,.98,.03,f"BTC hourly, 3c, price as of ts-{lag}")
else:
    import slowlib as s; M=s.markets(); Gs={c:hist.Fix(c) for c in ("btc","eth")}; TT=[]
    for coin in ("btc","eth"):
        for kind in ("above","between"):
            T=s.trades(kind,coin).join(M[["T","win","lo","hi"]],on="market"); T=T[T.win.notna()&(T.ts>T["T"]-10800)&(T.ts<T["T"]-120)&(T["T"]<=Gs[coin].X.end)]; TT.append((coin,T.assign(yes=(T.outcome=="Yes")==(T.side=="BUY"),q=np.where(T.side=="BUY",T.price,1-T.price))[["market","ts","yes","q","size"]]))
    for lag in (0,1,2,3,5,10,30,120): A=pd.concat([hist.join(Gs[c],M[["lo","hi","T","win"]],T,lag) for c,T in TT]).reset_index(drop=True); rule(A,15,120,.6,.98,.02,f"above/between, 2c, price as of ts-{lag}")
