"""Last two hours of above/between: is the cheap price still there 5-60 s later, and does the size matter?"""
import numpy as np, pandas as pd
B=pd.read_pickle("B3h.pkl"); X=B[(B.edge>=.02)&(B.edge<.15)&(B.q>=.6)&(B.q<=.98)&(B.left>=15)&(B.left<=120)&(B["size"]*B.q>=5)].sort_values(["market","ts"])
def pick(d):
    if d==0: return X.drop_duplicates("market")
    o=[]
    for _,g in X.groupby("market",sort=False):
        ts=g.ts.values; y=g.yes.values
        for i in range(len(g)):
            j=np.nonzero((ts>=ts[i]+d)&(ts<=ts[i]+d+300)&(y==y[i]))[0]
            if len(j): o.append(g.index[j[0]]); break
    return X.loc[o]
for d in (0,5,30,60,120):
    P=pick(d); r=P.ret/P.q; h=P.hret/P.q; dd=(h.groupby(P["T"]).sum()); rr=r.groupby(P["T"]).sum(); a=P["T"]<P["T"].median(); print(f"{d:3d} s later: {len(P)} buys, price {P.q.mean():.3f} fair {P.f.mean():.3f} won {P.won.mean():.3f} | raw {100*r.mean():+.1f}% (t {rr.mean()/rr.std()*len(rr)**.5:.1f}) | direction-free {100*h.mean():+.1f}% (t by day {dd.mean()/dd.std()*len(dd)**.5:.1f}), halves {100*h[a].mean():+.1f}/{100*h[~a].mean():+.1f}")
u=X.groupby(["market"]).apply(lambda g:(g["size"]*g.q).sum(),include_groups=False); dy=X.groupby("T").apply(lambda g:(g["size"]*g.q).sum(),include_groups=False); print("dollars taken at such prices: per market median",u.median().round(),"mean",u.mean().round(),"per day median",dy.median().round(),"mean",dy.mean().round())
for c in (50,200,1000,3000):
    g=X; cu=(g["size"]*g.q).groupby(g.market).cumsum()-g["size"]*g.q; k=np.clip(c-cu,0,g["size"]*g.q); days=(X["T"].max()-X["T"].min())/86400; print(f"  first ${c} per market: ${k.sum()/days:.0f}/day, direction-free {100*(g.hret/g.q*k).sum()/k.sum():+.2f}% = ${(g.hret/g.q*k).sum()/days:+.1f}/day, raw ${(g.ret/g.q*k).sum()/days:+.1f}/day")
