"""Does selling a losing lock before the end help? Entry = first moment of the rule, fill at the ask 1 s later (or shown ask); exit = bid 1 s after z falls under zs."""
import numpy as np, pandas as pd
F=pd.read_pickle("F6.pkl")
G={s:d for s,d in F.groupby("start")}
def run(z0,lo,hi,a,b,zs,late=False):
    m=(F.z>=z0)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(a,b)&F.agree
    X=F[m].drop_duplicates("start"); base=[];st=[];ns=0;saved=0;per=[]; good=0
    for r in X.itertuples():
        d=G[r.start]; d=d[d.sec>r.sec]
        px=r.askd
        pnl=r.won/px-1-.05*(1-px); base.append(pnl)
        zz=d.zv.values*r.su; bid=np.where(r.su>0,d.b1p.values,1-d.a1p.values)
        k=np.flatnonzero((zz<zs)&(d.secs_left.values>2))
        if len(k) and k[0]+1<len(bid):
            q=bid[k[0]+1]; q=0.0 if np.isnan(q) else q
            e=(q-.05*q*(1-q))/px-1-.05*(1-px); st.append(e); ns+=1; good+= (1-r.won)
        else: st.append(pnl)
        per.append(r.per)
    b=np.array(base); s=np.array(st); per=np.array(per)
    return f"n={len(b)} hold {100*b.mean():+.2f}% (sd {100*b.std():.1f}) | stop {100*s.mean():+.2f}% (sd {100*s.std():.1f}, worst {100*s.min():.0f}%) stopped {ns}, of them real losers {good} | P1 {100*b[per=='P1'].mean():+.2f}->{100*s[per=='P1'].mean():+.2f} P2 {100*b[per=='P2'].mean():+.2f}->{100*s[per=='P2'].mean():+.2f}"
for rule in ((2,.90,.99,20,120),(1.75,.90,.99,20,120),(1.5,.90,.99,20,120),(1.5,.80,.95,20,240),(1.25,.80,.95,20,240)):
    for zs in (-.5,0,.5,1): print(rule,"exit z<",zs,run(*rule,zs))
