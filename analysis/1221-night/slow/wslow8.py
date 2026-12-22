"""Is the hedge itself right? raw result regressed on the hedge's result: the slope has to be 1"""
import numpy as np, pandas as pd, wslow5 as w
A=w.A; A["hp"]=A.ret-A.hret; A["b6"]=(A.lefth//6).astype(int); P=A[w.base&(A.q>=.05)].drop_duplicates(["market","sd2","b6"]).copy(); P["y"]=P.won-P.f
def sl(X):
    x=X.hp.values; y=X.y.values; b=(x*y).sum()/(x*x).sum(); e=y-b*x; g=pd.DataFrame(dict(u=x*e,T=X["T"].values)).groupby("T").u.sum().values; se=np.sqrt((g**2).sum())/(x*x).sum(); up=x>0; c=lambda m:(x[m]*y[m]).sum()/(x[m]**2).sum(); return f"n {len(X):6d} slope {b:.3f} (se {se:.3f}) | hedge pays {c(~up):.2f}, hedge costs {c(up):.2f} | mean result {100*y.mean():+.2f}c hedge {100*x.mean():+.2f}c left {100*(y-x).mean():+.2f}c, with slope {100*(y-b*x).mean():+.2f}c"
print("all",sl(P)); 
for nm,g in (("yes",P.yes),("fav",P.q>=.5),("hours left",pd.cut(P.lefth,[0,2,6,24,48,96,400])),("kind",P.kind),("coin",P.coin),("Dec",P.half)):
    for n,x in P.groupby(g,observed=True): print(nm,n,sl(x))
for n,x in P[P.q>=.5].groupby([P.yes,P.half]): print("favourites yes/Dec",n,sl(x))
