import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, vexit, hist, warnings; warnings.filterwarnings("ignore")
from vsize import buys
c=sys.argv[1]; A5=pd.read_pickle(f"hs-{c}.pkl"); A=A5[3]; K=dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.04); P=buys(A,**K); R=vexit.sell(A,P,0.,nxt=2,minl=1.); R["edge"]=P.edge.values; R["size"]=(P["size"]*P.q).values; R["fav"]=P.q.values>=.5; R["y"]=R.pnl/R.q; x=R.h/R.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],R.y,rcond=None)[0][1]; R["free"]=R.y-b*x; R["left"]=P.left.values
g=lambda s,nm: print(nm,{(k if isinstance(k,str) else round(float(k),2) if not isinstance(k,pd.Interval) else f"{k.left:.0f}-{k.right:.0f}"):f"{100*v.free.mean():+.0f}% ({len(v)})" for k,v in R.groupby(s) if len(v)>3})
g(pd.to_datetime(R["T"]-1,unit="s").dt.strftime("%d%b"),"day"); g(pd.cut(R.left,[0,15,30,50,80,120]),"min left"); g(pd.cut(R.edge*100,[3.9,5,7,10,15,50]),"gap c"); g(pd.cut(R["size"],[0,10,20,50,100,1e6]),"$ print"); g(pd.cut(R.q*100,[29,50,70,85,96]),"price"); g(pd.to_datetime(R["T"]-1,unit="s").dt.hour//6*6,"UTC hour")
print("print size $: median",round(R["size"].median(),1),"mean",round(R["size"].mean(),1)); 
M,T=hist.load("s",c); T["usd"]=T.price*T["size"]; key=set(zip(P.market,P.ts)); T["hit"]=[k in key for k in zip(T.market,T.ts)]; w=T[T.hit].groupby("wallet").agg(n=("usd","size"),usd=("usd","sum")).sort_values("n",ascending=False); print("wallets at our buys:",len(w),w.head(8).to_dict("index")); w=T.groupby("wallet").agg(n=("usd","size"),usd=("usd","sum")).sort_values("usd",ascending=False); print("all:",len(w),w.head(6).round(0).to_dict("index"))
# how concentrated in time: how long does the gap last? next opposite information: same side trades within 60 s of the buy, gap with fresh price
G=A5[1]; o=[]
for r in P.itertuples():
    q=G[(G.market==r.market)&(G.yes==r.yes)&(G.ts>r.ts)&(G.ts<=r.ts+120)]; o.append(q.edge.max() if len(q) else np.nan)
o=np.array(o); print("another same-side trade in the next 2 min:",np.isfinite(o).mean().round(2),"of those still 3c+:",(o[np.isfinite(o)]>=.03).mean().round(2))
