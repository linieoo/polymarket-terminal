"""Very cheap sides (3-10c) days ahead: by week, by kind, how much hangs on single events, October"""
import far9, numpy as np, pandas as pd, sys, json
from concurrent.futures import ProcessPoolExecutor
B=dict(W=14400,H={"z":1},y=-.003,m=.01,q0=.03,q1=.0999,usd=10.)
def go(a): k,c,o=a; return pd.DataFrame(far9.book((k,c,o)),columns=["ts","pnl","put","hed","ev"]).assign(kind=k,c=c)
if __name__=="__main__":
    with ProcessPoolExecutor(4) as ex:
        for nm,x in (("first",{}),("late",{"late":1}),("against",{"opp":1})):
            D=pd.concat(ex.map(go,[(k,c,{**B,**x}) for k in ("above","between","hit","daily") for c in ("btc","eth")])); d=D.groupby(pd.to_datetime(D.ts//86400*86400,unit="s"))[["pnl","put","hed"]].sum().reindex(far9.DAYS,fill_value=0.); w=np.arange(51)//7; e=D.groupby("ev").pnl.sum().sort_values(); eh=D.groupby("ev").hed.sum().sort_values()
            print(f"== {nm}: ${d.put.mean():.0f}/day in, plain {d.pnl.mean():+.1f} (sd {d.pnl.std():.0f}, up {100*(d.pnl>0).mean():.0f}%, worst {d.pnl.min():.0f}), no direction {d.hed.mean():+.1f} | weeks plain "+" ".join(f"{v:+.0f}" for v in d.pnl.groupby(w).sum())+" | no direction "+" ".join(f"{v:+.0f}" for v in d.hed.groupby(w).sum())); print("   by kind:"," | ".join(f"{k} {g.pnl.sum()/51:+.1f}/{g.hed.sum()/51:+.1f} on ${g.put.sum()/51:.0f}" for k,g in D.groupby("kind"))," | coins:"," | ".join(f"{k} {g.pnl.sum()/51:+.1f}/{g.hed.sum()/51:+.1f}" for k,g in D.groupby("c"))); print(f"   {len(e)} events; without the best 5: plain {(e.sum()-e[-5:].sum())/51:+.1f}, no direction {(eh.sum()-eh[-5:].sum())/51:+.1f}; best {e.index[-1]} {e.iloc[-1]:+.0f}, worst {e.index[0]} {e.iloc[0]:+.0f}")
        for nm,x in (("October first",{}),("October late",{"late":1}),("October against",{"opp":1})): D=pd.concat(ex.map(go,[("hit",c,{**B,**x,"oct":1}) for c in ("btc","eth")])); print(f"== {nm}: ${D.put.sum()/31:.0f}/day in, plain {D.pnl.sum()/31:+.1f}, no direction {D.hed.sum()/31:+.1f}")
