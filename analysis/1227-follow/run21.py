import sys; sys.path.insert(0,"/home/user/lead")
import run20 as Q
from run20 import *
base=Q.B
def group(lo,hi,n=10,sample=None):
    x=base[(base.skill>lo)&(base.skill<=hi)&(base.ON>=n)&(base.bought==1)]
    if sample and len(x)>sample: x=x.sample(sample,random_state=3)
    return x
def res(name,s,**kw):
    f=fills(s,30,86400,.03,20.,200.,whole=False,opp=False); f=f[f.stake>=1]; out=[]
    for lab,k in (("hold",None),("24 h",dict(hours=24)),("48 h",dict(hours=48)),("10c or 48 h",dict(hours=48,target=.1)),("5c or 48 h",dict(hours=48,target=.05))):
        r=f if k is None else sold(f,**k); q=r.groupby("ev").pn.sum(); out.append(f"{lab} {100*r.pn.sum()/r.stake.sum():+5.1f}% (t {q.mean()/q.std()*len(q)**.5:+.1f})")
    print(f"  {name:28s} {len(s):6d} signals {len(f):6d} buys, they {f.c.mean():.2f} we {f.c_f.mean():.2f}: "+", ".join(out))
if __name__=="__main__":
    n=len(group(2,9)); print(n)
    for name,lo,hi in (("skill over 2",2,9),("1.25 to 2",1.25,2),(".5 to 1.25",.5,1.25),("-.25 to .5",-.25,.5),("-1 to -.25",-1,-.25),("under -1",-9,-1)): res(name,group(lo,hi,sample=n))
    x=T[(T.bought==1)&(T.usd>=20)&T.c.between(.03,.95)&T.won.notna()&T.ev.map(done).notna()].sample(60000,random_state=5).copy(); x["cat"]=x.ev.map(e.cat); x["k"]=K(x); x["at0"]=x.ts.astype("float64"); x["skill"]=0.; x["ON"]=0
    for c in ("c_f","fee_f","ts_f","stake","pn","own"): x[c]=0.
    res("any buys of $20+, anyone",x.sort_values("ts"))
