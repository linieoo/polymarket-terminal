"""The v rules' buys, sold by a limit order at our fair price + y instead of into the bid. Hedge of the limit sale booked after the fill."""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import rest3; from rest2 import out; from vsize import buys
def ln(P,x,h,days):
    w=20/P.q; d=pd.DataFrame(dict(T=P["T"],r=x*w,f=(x-.9*h)*w)); t=d.groupby("T").f.sum(); return f"{100*d.f.mean()/20:+5.1f}% (t {t.mean()/t.std()*len(t)**.5:+.1f}) ${d.f.sum()/days:+5.1f}, raw {d.r.sum()/days:+5.1f}/day sd {d.groupby(d['T']//86400).r.sum().std():.0f}"
D=rest3.data(3); K={"BTC strikes":(4,110,300,.04,.2,.9),"ETH strikes":(4,110,300,.04,.2,.9),"noon new (2 s)":(15,175,600,.03,.3,.95),"noon BTC Sep-Oct":(15,175,600,.03,.3,.95),"noon ETH Sep-Oct":(15,175,600,.03,.3,.95),"noon SOL":(15,175,600,.03,.3,.95),"BTC 4h old":(4,175,600,.04,.2,.9),"ETH daily":(15,175,600,.03,.3,.95),"SOL hourly new":(4,50,300,.04,.2,.9),"BTC hourly new":(4,50,300,.04,.2,.9)}
for nm,(l0,l1,gap,m,q0,q1) in K.items():
    A=D[nm](); days=(A["T"].max()-A["T"].min())/86400+1; P=buys(A,gap=gap,nmax=5,l0=l0,l1=l1,q0=q0,q1=q1,m=m).copy()
    P["h"]=P.ret-P.hret; P["yes"]=P.yes.astype(bool)
    o=[f"held {ln(P,*out(A,P,'held'),days)}",f"into the bid {ln(P,*[a if i else a for i,a in enumerate(out(A,P,'taker'))],days)}"]
    for y in (0.,.02,.04): o.append(f"limit +{100*y:.0f}c {ln(P,*out(A,P,'limit',y),days)}")
    print(f"{nm:17s} {len(P):5d} buys | "+" | ".join(o),flush=True)
