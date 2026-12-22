"""Daily Up/Down windows (noon to noon): the v4 / h3 rule in the last three hours"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, slope, warnings; warnings.filterwarnings("ignore")
out=[]
for coin in ("btc","eth"):
    G=hist.Fix(coin); T=pd.read_pickle(f"/home/user/audit/hr/M-1d-{coin}.pkl"); F=G.F; t=T.ts.values.astype(float); h=np.maximum((T.end.values-40.-t)/60,1/3); x=np.where(T.buyup,T.z,-T.z)*np.sqrt(F.var(F.idx(t),h)); kb=G.X(t-1)*np.exp(-x); W=T.assign(kb=kb).groupby("start").agg(lo=("kb","median"),spread=("kb",lambda v:(v.quantile(.9)-v.quantile(.1))/v.median()*1e4),T=("end","first"),up=("up","first")); W["hi"]=np.inf; W["win"]=W.up.astype(float); print(coin,len(W),"windows, K spread bp",W.spread.median().round(2)); W.index=[f"{coin}{i}" for i in W.index]
    Y=T[(T.left<=10800)&(T.left>=60)].assign(market=lambda d:coin+d.start.astype(str),yes=lambda d:d.buyup.astype(bool))[["market","ts","yes","q","size"]]; out.append(hist.join(G,W,Y,2))
A=pd.concat(out).reset_index(drop=True); A["T"]=A["T"].astype(int); print(len(A),"trades in the last 3 h, $",round((A.q*A["size"]).sum()))
A.to_pickle("daily.pkl")
for nm,(l0,l1,q0,q1,m) in {"v4 rule 15-120 min":(15,120,.6,.98,.02),"h3 rule 7-120 min":(7,120,.5,.98,.02),"7-180 min":(7,180,.5,.98,.02),"2-7 min":(2,7,.5,.98,.02),"underdogs 7-180":(7,180,.05,.5,.02)}.items():
    X=A[(A.edge>=m)&(A.edge<.15)&(A.q>=q0)&(A.q<=q1)&(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)]; P=hist.pick(X,0); 
    if len(P)>8: slope.ab(P,nm)
    P=hist.pick(X,30)
    if len(P)>8: slope.ab(P,"   30 s later")
