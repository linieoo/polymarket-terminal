import pandas as pd, numpy as np
O=pd.read_pickle("a1orders.pkl"); O["fresh"]=O.edge-O.u60; O["day"]=pd.to_datetime(O.ts,unit="ms").dt.date
def st_(g): w=g.groupby("window").r.sum(); return f"{len(g):5d} ${g.c.sum():7.0f} {g.r.sum():+6.0f} = {100*g.r.sum()/g.c.sum():+5.1f}% (t {w.sum()/max((w**2).sum()**.5,1e-9):+.1f})"
one=O.sort_values("ts").drop_duplicates(["window","outcome","ts"]); u=O.groupby(["window","outcome",O.ts//3000]).first().reset_index(drop=True)  # one buy per side and 3 seconds over all bots
for nm,g in (("every bot",O),("each moment once",u),("a1fav",O[O.bot=="a1fav"]),("a1",O[O.bot=="a1"]),("a1fe",O[O.bot=="a1fe"])):
    print("==",nm); 
    for a,b in ((-.5,0),(0,.02),(.02,.03),(.03,.04),(.04,.06),(.06,.1),(.1,.5)):
        k=(g.fresh>=a)&(g.fresh<b); 
        if k.sum()>20: print(f"  fresh gap {100*a:+4.0f}..{100*b:+4.0f}c {st_(g[k])} | plain edge {100*g.edge[k].mean():.1f}c")
    for a,b in ((0,.03),(.03,.04),(.04,.06),(.06,.1),(.1,.5)):
        k=(g.edge>=a)&(g.edge<b)
        if k.sum()>20: print(f"  our edge  {100*a:+4.0f}..{100*b:+4.0f}c {st_(g[k])}")
g=u; print(g.groupby("day").apply(lambda v:pd.Series({"all":st_(v),"fresh>=4c":st_(v[v.fresh>=.04]) if (v.fresh>=.04).any() else ""})).to_string())
