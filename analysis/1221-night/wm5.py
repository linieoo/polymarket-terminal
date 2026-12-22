"""What do the skilled takers react to? Binance moves before the trade, the model's fair value, the book, by wallet"""
import sys; sys.path.insert(0,"/home/user/audit/work"); import numpy as np, pandas as pd, time
import fair01
from pxlib import load_px
t0=time.time(); src,recv,ts,px,off=load_px(); print("sources",np.unique(src),len(px))
bi=src==2; bt,bp=ts[bi],px[bi]; o=np.argsort(bt,kind="stable"); bt,bp=bt[o],bp[o]
def at(t): i=np.searchsorted(bt,t,side="right")-1; return np.where(i>=0,bp[np.clip(i,0,None)],np.nan)
T=pd.read_pickle("/tmp/wm_T.pkl"); G=[6,116,647,23,2334,445,887,844,123,15,31,2,7075,1247,1632,3474,1116]
rng=np.random.default_rng(0); base=T[(T.pb.between(.1,.9))].sample(60000,random_state=1).assign(wallet=-1); q=pd.concat([T[T.wallet.isin(G)],base]).reset_index(drop=True)
s=np.where(q.up,1,-1); t=q.ts.values*1000
for a,b in ((-30,-10),(-10,-3),(-3,-1),(-1,0),(0,1),(1,2),(2,5)): q[f"b{a}_{b}"]=1e4*s*(at(t+b*1000+0)/at(t+a*1000)-1)
# model fair on 5m
pmv=np.full(len(q),np.nan)
for st,g in q[q.ser=="5m"].groupby("start"):
    if st not in fair01.O5.index: continue
    f=fair01.fair(st,st+1,st+298)
    if f is None: continue
    tg,p,z,sd,lead=f; i=np.clip(((g.ts.values*1000-tg[0])//100).astype(int),0,len(tg)-1)
    pmv[g.index.values]=np.where(g.up.values,p[i],1-p[i])
q["pm"]=pmv
q["edge"]=q.pm-q.pb-.05*q.pb*(1-q.pb); C=[c for c in q.columns if c.startswith("b-") or c.startswith("b0") or c.startswith("b1_") or c.startswith("b2_")]
R=q.groupby("wallet").agg(n=("pb","size"),usd=("usd","sum"),**{c:(c,"mean") for c in C},edge=("edge","mean"),mo2=("mo2","mean"),mo5=("mo5","mean"),mo15=("mo15","mean"),win=("win","mean"))
R[["edge","mo2","mo5","mo15","win"]]*=100; pd.set_option("display.width",300); print(R.round(2).to_string()); q.to_pickle("/tmp/wm_q.pkl"); print(round(time.time()-t0,1),"s")
