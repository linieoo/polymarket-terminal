"""Candidate rules for the new safe bots under three fill assumptions: shown ask, ask a second later, price a real taker paid 1-2 s later."""
import numpy as np, pandas as pd
F=pd.read_pickle("F7.pkl"); R=pd.read_pickle("R.pkl"); T=pd.read_pickle("T.pkl")
R=R[R.len==300]; R["sec"]=(R.start+R.len-R.left).astype(int); T["sec"]=np.floor(T.ts).astype(int)-1
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")&(T.left<290)].groupby(["start","sec","up_buy"]).agg(p=("pb","mean")).reset_index()
def f(r,won,per): 
    s=f"{len(r)}w {int((~won).sum())}L {100*r.mean():+.2f}%"
    for p in ("P1","P2"): s+=f" {p} {100*r[per==p].mean():+.2f}"
    return s
def show(z0,lo,hi,a,b,zmax=99):
    m=(F.z>=z0)&(F.z<zmax)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(a,b)&F.agree
    X=F[m].drop_duplicates("start"); A=f(X.won/X.askd-1-.05*(1-X.askd),X.won==1,X.per)
    Ae=f(X["x-0.5"]/X.askd-1-.05*(1-X.askd),X.won==1,X.per)
    Y=X[(X.ask1<=hi+1e-9)&(X.dt1<3000)]; B=f(Y.won/Y.ask1-1-.05*(1-Y.ask1),Y.won==1,Y.per)
    q=R[(R.zv.abs()>=z0)&(R.zv.abs()<zmax)&R.agree&R.left.between(a,b)][["start","sec","zv","up","per"]].copy(); q["up_buy"]=(q.zv>0).astype(int)
    y=q.assign(sec=q.sec+1).merge(x,on=["start","sec","up_buy"]); y=y[(y.p>=lo-1e-9)&(y.p<=hi+1e-9)].sort_values(["start","sec"]).drop_duplicates("start")
    w=(y.up_buy==1)==y.up; C=f(y.up.eq(y.up_buy==1)/y.p-1-.05*(1-y.p),w,y.per)
    print(f"z>={z0} {lo}-{hi} {a}-{b}s | shown {A} | with exit {Ae} | +1s {B} | paid {C}")
for r in ((2,.90,.99,20,120),(2,.90,.99,10,240),(2.25,.90,.99,10,240),(2,.80,.97,20,240),(1.75,.80,.95,20,240),(1.75,.80,.97,20,240),(1.75,.85,.97,20,240),(1.6,.80,.96,20,240),(1.75,.90,.97,20,240),(1.75,.90,.98,20,240),(1.9,.90,.98,20,240),(2,.90,.98,20,240),(1.5,.70,.90,20,240),(2,.97,.999,10,120),(2.5,.97,.999,10,240),(3,.97,.999,10,240)): show(*r)
