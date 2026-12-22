"""Hourly, 4-hour and daily windows before the last four minutes: takers' prices against the slow fair price (two-year volatility model, Binance spot, exact price to beat)."""
import sys, glob, os; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow","/home/user/audit/scripts"]; import numpy as np, pandas as pd, hr2, hr3, fair, slowall, warnings; warnings.filterwarnings("ignore")
c=hr2.c
def build(kind,coin):
    F=fair.Fair(slowall.SY[coin]); X=slowall.Spot(coin); M=hr2.markets(); M=M[(M.kind==kind)&(M.coin==coin)].dropna(subset=["k","final"]).drop_duplicates("start").set_index("start"); M["K"]=M.k.astype(float); M["F"]=M.final.astype(float); M["up"]=M.F>=M.K; M["end"]=M.index+M.step
    T=pd.read_csv(hr2.rd(hr2.D+f"updown-{kind}-{coin}.csv.zst"),dtype={"wallet":str}).join(M[["end","K","F","up","step"]],on="start").dropna(subset=["K"]); T["left"]=T.end-T.ts; T=T[(T.left>=60)&(T.left<=T.step)&(T.end<=X.end-5)&(T.start>X.s0+100)].reset_index(drop=True); t=T.ts.values.astype(float)
    if coin=="btc": i=(T.ts.values-c.S0-2).astype(int); gap=c.gap[i]; Kb=T.K.values-gap; S=np.where(np.isnan(c.bn[i+1]),X(t-1),c.bn[i+1])
    else:
        cs=np.r_[0,np.cumsum(X.x)]; j=(T.start.values-X.s0).astype(int); Kb=(cs[j]-cs[np.maximum(j-60,0)])/60; S=X(t-1)
    End=T.end.values.astype(float)-40; h=(End-t)/60; ii=F.idx(t); sd=np.sqrt(F.var(ii,h)); z=np.log(S/Kb)/sd; p=F.above(t,End,Kb,S)
    T["buyup"]=(T.outcome=="Up")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price); T["pc"]=np.where(T.buyup,p,1-p); T["z"]=np.where(T.buyup,z,-z); T["won"]=(T.buyup==T.up.astype(bool)).astype(float); T["ret"]=T.won-T.q-.01*T.q*(1-T.q); T["edge"]=T.pc-T.q-.01*T.q*(1-T.q); T["usd"]=T.q*T["size"]; T["kind"]=kind; T["coin"]=coin; T["nyh"]=pd.to_datetime(T.end,unit="s",utc=True).dt.tz_convert("America/New_York").dt.hour; return T
if __name__=="__main__":
    for k in sys.argv[1:]:
        kind,coin=k.split("-"); T=build(kind,coin); T.to_pickle(f"/home/user/audit/hr/M-{k}.pkl"); print("=====",k,T.start.nunique(),"windows",len(T),"trades")
        for l0,l1 in (((4,10),(10,20),(20,30),(30,45),(45,60)) if kind=="1h" else ((4,20),(20,60),(60,120),(120,240)) if kind=="4h" else ((4,60),(60,240),(240,720),(720,1440))):
            b=T[(T.left>=l0*60)&(T.left<l1*60)]; print(f" {l0}-{l1} min left"); print(b.groupby(pd.cut(b.z,[-50,-1,0,.5,1,1.5,2,2.5,3,100]),observed=True).apply(lambda v:pd.Series({"trades":len(v),"windows":v.start.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"fair":np.average(v.pc,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"w won":v.groupby("start").won.mean().mean(),"w fair":v.groupby("start").pc.mean().mean(),"w q":v.groupby("start").q.mean().mean(),"ret c":100*np.average(v.ret,weights=v["size"]),"w ret c":100*v.groupby("start").ret.mean().mean()}),include_groups=False).round(3).to_string())
