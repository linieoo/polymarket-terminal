import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
F=pd.read_pickle("/tmp/pr.pkl")
b=F[[f"b{i}s" for i in range(1,6)]].fillna(0).values; a=F[[f"a{i}s" for i in range(1,6)]].fillna(0).values
F["i5"]=np.log((b.sum(1)+20)/(a.sum(1)+20)); F["ai"]=F.i5.abs(); F["s"]=np.where(F.i5>0,1,-1)
F["m0"]=np.where(F.s>0,F.m,1-F.m)
F["ask0"]=np.where(F.s>0,F.a1p,1-F.b1p); F["w1"]=np.where(F.s>0,F.up,1-F.up)
F=F.sort_values(["start","ts"]).reset_index(drop=True)
# next row (about 1 s later): price of the same side
g=F.groupby("start"); n_a=g.a1p.shift(-1); n_b=g.b1p.shift(-1); n_t=g.ts.shift(-1)-F.ts
F["askn"]=np.where(F.s>0,n_a,1-n_b); F.loc[n_t>2000,"askn"]=np.nan
fee=lambda p:.05*p*(1-p)
def rep(X,nm):
    r0=X.w1-X.ask0-fee(X.ask0); r1=X.w1-X.askn-fee(X.askn); ms=[(100*(X.s*X[y]-(X.ask0-X.m0)-fee(X.ask0)).mean()) for y in ("y2","y15","y30")]
    wm=X.assign(r=r0).groupby("start").r.mean(); 
    print(f"{nm:34s} n {len(X):6d} w {X.start.nunique():4d} ask {X.ask0.mean():.3f} | net of fee+spread at shown ask: 2s {ms[0]:+.2f} 15s {ms[1]:+.2f} 30s {ms[2]:+.2f} outcome {100*r0.mean():+.2f}c (t by window {wm.mean()/wm.std()*np.sqrt(len(wm)):+.1f}) | at ask 1 s later: outcome {100*r1.mean():+.2f}c, ask moved {100*(X.askn-X.ask0).mean():+.2f}c")
X=F[(F.m>.05)&(F.m<.95)]
for per in ("P1","P2"):
    x=X[X.per==per]
    for th in (1,1.25,1.5,2,2.5,3): rep(x[x.ai>=th],f"{per} |i5|>={th}")
print()
for lo,hi in ((5,30),(30,60),(60,120),(120,180),(180,240),(240,300)):
    rep(X[X.secs_left.between(lo,hi)&(X.ai>=1.5)],f"left {lo}-{hi} |i5|>=1.5")
for lo,hi in ((.05,.2),(.2,.35),(.35,.5),(.5,.65),(.65,.8),(.8,.95)):
    rep(X[X.m0.between(lo,hi)&(X.ai>=1.5)],f"price of side {lo}-{hi} |i5|>=1.5")
# does the nowcast add: gap in the side's direction
X=X.assign(gs=X.s*X.gap)
for lo,hi in ((-9,-.5),(-.5,-.2),(-.2,0),(0,.2),(.2,.5),(.5,9)):
    rep(X[X.gs.between(lo,hi)&(X.ai>=1.5)],f"model-book gap toward side {lo}..{hi}")
