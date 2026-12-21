import sys; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import numpy as np, pandas as pd
from scipy.stats import t as tdist
R=pd.read_pickle("/home/user/audit/work/R.pkl"); T=pd.read_pickle("/home/user/audit/work/T.pkl")
R=R[R.len==300]; R["sec"]=(R.start+R.len-R.left).astype(int); T["sec"]=np.floor(T.ts).astype(int)-1
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
c=np.sqrt(5/3); R["pd"]=tdist.cdf(R.zv.abs()*c,5)
x=T[(T.ser=="5m")&(T.left<290)]
g=x.groupby(["start","sec","up_buy"]).agg(p=("pb","mean"),pmin=("pb","min"),usd=("cost","sum")).reset_index()
print("windows with trades",g.start.nunique())
q=R[R.zv.notna()][["start","sec","left","zv","pd","up","per","agree"]].copy(); q["up_buy"]=(q.zv>0).astype(int)
t=lambda v:v.dropna().mean()/v.dropna().std()*np.sqrt(v.notna().sum()) if v.notna().sum()>2 else 0
def run(shift,p0,p1,e0,e1,a=15,b=240,agree=True,lo=.05,hi=.99):
    m=(q.pd>=p0)&(q.pd<p1)&q.left.between(a,b)
    if agree: m&=q.agree
    y=q[m].assign(sec=q.sec[m]+shift).merge(g,on=["start","sec","up_buy"])
    y["edge"]=y.pd-y.p-.05*y.p*(1-y.p)
    y=y[(y.edge>=e0)&(y.edge<e1)&(y.p>=lo)&(y.p<=hi)].sort_values(["start","sec"]).drop_duplicates("start")
    w=(y.up_buy==1)==y.up; r=w/y.p-1-.05*(1-y.p)
    s=f"+{shift}s p {p0}-{p1} edge {e0}-{e1}: n {len(y)} price {y.p.mean():.3f} won {100*w.mean():.1f}% {100*r.mean():+.1f}% t{t(r):+.1f}"
    for per in ("P0","P1","P2"): s+=f" {per} n{(y.per==per).sum()} {100*r[y.per==per].mean():+.1f}"
    return y,s
if __name__=="__main__":
    for shift in (0,1,2):
        for p0 in (.75,.8,.85,.9,.93,.96):
            for e0 in (.02,.03,.05,.08):
                print(run(shift,p0,1.01,e0,1)[1])
        print()
