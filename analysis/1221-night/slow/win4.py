"""4-hour, daily and hourly Up/Down windows with the fixed-strike fair price the slow bots use (last three hours)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, slope, warnings; warnings.filterwarnings("ignore")
def table(kind,coin):
    G=hist.Fix(coin); T=pd.read_pickle(f"/home/user/audit/hr/M-{kind}-{coin}.pkl"); F=G.F; t=T.ts.values.astype(float); h=np.maximum((T.end.values-40.-t)/60,1/3); x=np.where(T.buyup,T.z,-T.z)*np.sqrt(F.var(F.idx(t),h)); kb=G.X(t-1)*np.exp(-x); W=T.assign(kb=kb).groupby("start").agg(lo=("kb","median"),T=("end","first"),up=("up","first")); W["hi"]=np.inf; W["win"]=W.up.astype(float); W.index=[f"{kind}{coin}{i}" for i in W.index]
    Y=T[(T.left<=10800)&(T.left>=60)].assign(market=lambda d:kind+coin+d.start.astype(str),yes=lambda d:d.buyup.astype(bool))[["market","ts","yes","q","size"]]; A=hist.join(G,W,Y,2); A["T"]=A["T"].astype(int); return A
if __name__=="__main__":
    for kind in ("4h","1h"):
        for coin in ("btc","eth"):
            A=table(kind,coin); A.to_pickle(f"w4-{kind}-{coin}.pkl"); print("==",kind,coin,len(A),"trades, last 3 h $",round((A.q*A["size"]).sum()))
            R={"15-120 min .6-.98 2c":(15,120,.6,.98,.02),"7-120 min .5-.98 2c":(7,120,.5,.98,.02),"7-180 min .5-.98 2c":(7,180,.5,.98,.02),"7-180 min .5-.98 3c":(7,180,.5,.98,.03)} if kind=="4h" else {"7-50 min .5-.98 2c":(7,50,.5,.98,.02),"15-50 min .6-.98 2c":(15,50,.6,.98,.02)}
            for nm,(l0,l1,q0,q1,m) in R.items():
                X=A[(A.edge>=m)&(A.edge<.15)&(A.q>=q0)&(A.q<=q1)&(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)]
                for d in (0,30):
                    P=hist.pick(X,d); 
                    if len(P)>8: slope.ab(P,nm+f", {d} s later")
