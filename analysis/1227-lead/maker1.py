"""what the other side of the trades earned: resting orders around Kalshi's price"""
import pandas as pd,numpy as np
R=pd.read_pickle("rain.pkl"); R=R[R.wide<=.1].assign(m=lambda x:x.k+x.city); Z=pd.read_pickle("gas.pkl").assign(m=lambda x:x.k+x.l)
for nm,x in (("rain",R),("gas",Z)):
    x=x[(x.c>.02)&(x.c<.98)&x.f.notna()].copy(); days=x.k.nunique(); x["gap"]=x.f-x.c; x["mk"]=(x.c-x.won)*x["size"]       # what the maker made
    print(nm,"days",days,"| all trades a day: $",round(x.usd.sum()/days),"| takers made",round(((x.won-x.c)*x["size"]).sum()/days,1),"a day before fees")
    for a,b in ((-1,-.1),(-.1,-.05),(-.05,-.03),(-.03,-.02),(-.02,-.01),(-.01,.01),(.01,.03),(.03,1)):
        y=x[(x.gap>=a)&(x.gap<b)]; 
        if len(y): d=y.groupby("k").mk.sum().reindex(x.k.unique()).fillna(0); print(f"  taker pays {-100*b:+.0f} to {-100*a:+.0f}c over Kalshi: {len(y)/days:5.1f} trades a day, {y['size'].sum()/days:6.0f} shares a day in {y.m.nunique()/days:.1f} markets, maker's gain {100*y.mk.sum()/y['size'].sum():+5.1f}c a share, ${d.mean():+6.1f} a day (t {d.mean()/d.std()*days**.5:+.1f}, up {(d>0).sum()}); capped at 40 shares a trade ${((y.c-y.won)*np.minimum(y['size'],40)).sum()/days:+.1f}")
