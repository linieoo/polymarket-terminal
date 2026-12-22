"""Whose price is right when Kalshi's and ours differ: hedged result of a trade on the gap (slope 1: ours, 0: Kalshi's)."""
import sys; import numpy as np, pandas as pd
A5=pd.read_pickle(sys.argv[1]); b=.9
for ag,J in zip((1,3,5),A5):
    x=.07*J.q*(1-J.q) if "k" in sys.argv[2:] else .01*J.q*(1-J.q); J=J.assign(gap=J.edge+x,y=J.ret-b*(J.ret-J.hret)+x); J=J[(J.left>=4)&(J.q>=.05)&(J.q<=.95)&(J.gap.abs()<.3)]
    for lab,g in (("all",J),("4-30 min",J[J.left<30]),("30-60",J[(J.left>=30)&(J.left<60)]),("60-120",J[J.left>=60])):
        if len(g)<50: continue
        w=np.minimum(g["size"].values,2000.) if "w" in sys.argv else np.ones(len(g)); X=np.c_[np.ones(len(g)),g.gap.values]; A=X.T@(X*w[:,None]); be=np.linalg.solve(A,X.T@(w*g.y.values)); e=(g.y.values-X@be)*w; S=pd.DataFrame(X*e[:,None]).groupby(g["T"].values).sum().values; V=np.linalg.inv(A)@(S.T@S)@np.linalg.inv(A); print(f"price {ag} s old, {lab:9s} {len(g):6d} trades: slope {be[1]:+.2f} (se {V[1,1]**.5:.2f}), flat part {100*be[0]:+.2f}c (se {100*V[0,0]**.5:.2f}), mean |gap| {100*g.gap.abs().mean():.1f}c, sd of gap {100*g.gap.std():.1f}c")
