"""Noon strikes, last three hours: which margin, which limit sale, how many dollars, which side"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import rest3; from rest2 import fills,out
D=rest3.data(1); S={k:D[k]() for k in ("noon new (2 s)","noon BTC Sep-Oct","noon ETH Sep-Oct","noon SOL")}
def st(P,x,h,days):
    w=P.u/P.q; d=pd.DataFrame(dict(T=P["T"],r=x*w,f=(x-.9*h)*w)); t=d.groupby("T").f.sum(); return d.f.sum()/w.sum()*100, t.mean()/t.std()*len(t)**.5, d.f.sum()/days, d.r.sum()/days, d.groupby("T").r.sum().std()
days={k:(A["T"].max()-A["T"].min())/86400+1 for k,A in S.items()}
def show(nm,f):
    o=[]
    for k in S:
        r=f(k); o.append(f"{k[5:16]:11s} {r[0]:+5.1f}c (t {r[1]:+.1f}) ${r[2]:+5.1f} raw {r[3]:+5.1f} sd {r[4]:3.0f}" if r else "few")
    print(f"{nm:34s} | "+" | ".join(o),flush=True)
C={}
for m in (.04,.05,.06,.08):
    for k in S: C[m,k]=fills(S[k],m,10,l1=180)
    for y in (0.,.02,.04): show(f"rest {100*m:.0f}c, sale +{100*y:.0f}c",lambda k:st(C[m,k],*out(S[k],C[m,k],"limit",y),days[k]))
for u in (50.,150.):
    for k in S: C[u,k]=fills(S[k],.05,10,l1=180,cap=u)
    show(f"rest 5c, sale +2c, ${u:.0f} an order",lambda k:st(C[u,k],*out(S[k],C[u,k],"limit",.02),days[k]))
for nm,q0,q1 in (("price 5-20c",.05,.2),("price 20-50c",.2,.5),("price 50-80c",.5,.8),("price 80-93c",.8,.94)):
    def f(k):
        P=C[.05,k]; P=P[(P.q>=q0)&(P.q<q1)]; return st(P,*out(S[k],P,"limit",.02),days[k]) if len(P)>=15 else None
    show("rest 5c, sale +2c, "+nm,f)
for nm,a,b in (("10-30 min left",10,30),("30-90 min",30,90),("90-180 min",90,180)):
    def f(k):
        P=C[.05,k]; P=P[(P.left>=a)&(P.left<b)]; return st(P,*out(S[k],P,"limit",.02),days[k]) if len(P)>=15 else None
    show("rest 5c, sale +2c, "+nm,f)
