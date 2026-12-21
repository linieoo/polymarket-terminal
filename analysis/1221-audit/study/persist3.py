"""Prices only, whole week incl. 14-17 Dec (never used for the thresholds): how often is the leader wrong, bought at once vs after n seconds of lasting certainty"""
import numpy as np, pandas as pd
R=pd.read_pickle("/home/user/audit/work/R.pkl"); R=R[(R.len==300)].sort_values(["start","left"],ascending=[True,False]).reset_index(drop=True)
g=R.groupby("start",sort=False); sg=np.sign(R.zv)
for n in (1,3,4,6,11):
    mn=g.zv.rolling(n,min_periods=n).min().reset_index(level=0,drop=True); mx=g.zv.rolling(n,min_periods=n).max().reset_index(level=0,drop=True); R[f"m{n}"]=np.where(sg>0,mn,-mx)
R["wrong"]=(R.zv>0)!=R.up.astype(bool)
for a,b in ((20,120),(10,240)):
    for z in (1.5,1.75,2.0,2.5):
        for n in (1,4,6,11):
            X=R[(R[f"m{n}"]>=z)&R.agree&R.left.between(a,b)].drop_duplicates("start")
            print(f"{a}-{b}s z>={z} for {n-1:2d} s: {len(X)}w wrong {int(X.wrong.sum())} = {100*X.wrong.mean():.2f}% | "+" ".join(f"{p} {int(X.wrong[X.per==p].sum())}/{(X.per==p).sum()}={100*X.wrong[X.per==p].mean():.2f}%" for p in ("P0","P1","P2")))
