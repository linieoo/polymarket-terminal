"""'Hit' markets in their last three hours: P(touch) = 2 x P(beyond the strike at the end) with the short-horizon volatility"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
R=[]
for c in ("btc","eth"):
    J=pd.read_pickle(f"J-hit-{c}.pkl"); J["ts"]=J.ts.astype(int); J["T"]=J["T"].astype(int); J=J[(J["T"]-J.ts<=10800)&(J["T"]-J.ts>=300)&(~J.dead)].copy(); G=hist.Fix(c); J=J[(J.ts>G.X.s0+200)&(J.ts<G.X.end-10)]
    for lag in (2,):
        S=G.X(J.ts.values-lag); up=J.up.values==1; K=J.lo.values; pu=G.up(J.ts.values.astype(float),J["T"].values.astype(float),K,S); p=np.where(up,2*pu,2*(1-pu)); beyond=np.where(up,S>=K,S<=K); J["pt"]=np.clip(p,0,1); J=J[~beyond]
    J["f2"]=np.where(J.yes,J.pt,1-J.pt); J["e2"]=J.f2-J.q-J.fee*J.q*(1-J.q); J["r"]=J.won-J.q-J.fee*J.q*(1-J.q); J["coin"]=c; R.append(J); print(c,len(J),"trades",J.market.nunique(),"markets $",round((J.q*J["size"]).sum()),"touched",round(J.groupby("market").win.first().mean(),3),"avg P",round(J.groupby("market").pt.first().mean(),3))
R=pd.concat(R); R=R[(R.q>=.03)&(R.q<=.97)]; R["m"]=(R["T"]-R.ts)/60; R["b"]=R.ts//300; R=R.sort_values("ts").drop_duplicates(["market","yes","b"])
def line(g): w=g.groupby("T").r.agg(["sum","size"]); m=g.r.mean(); return f"{len(g):5d} trades ({g['T'].nunique()} ends) price {g.q.mean():.2f} fair {g.f2.mean():.2f} won {g.won.mean():.2f} -> {100*m:+.1f}c (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(g)):+.1f}) = {100*(g.r/g.q).mean():+.0f}%"
for sd in (True,False):
    for a,b in ((-.5,-.05),(-.05,-.02),(-.02,.02),(.02,.04),(.04,.08),(.08,.5)): g=R[(R.yes==sd)&(R.e2>=a)&(R.e2<b)]; print("buys Yes" if sd else "buys No ",f"gap {100*a:+.0f}..{100*b:+.0f}c",line(g) if len(g)>=20 else len(g))
g=R[(R.e2>=.03)]; print("all 3c+",line(g),"| 5-60 min",line(g[g.m<60]),"| 60-180",line(g[g.m>=60]),"| $",round((g.q*g["size"]).sum()/((R["T"].max()-R["T"].min())/86400)),"a day")
