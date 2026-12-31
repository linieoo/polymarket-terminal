"""g8's rule by price paid, 1 Nov - 14 Dec (prices real takers paid): do the 97-98c buys pay for themselves?"""
import numpy as np, pandas as pd, sys
sys.path[:0] = ["/home/user/ad/analysis/1221-night", "/home/user/audit/scripts"]; sys.argv = ["x", "5m"]
import sixwk as s
X, W, Z, Ls = s.prep("5m", 300)
for lag in (1, 2):
    p = s.rule(X, W, Z, Ls, "", lag=lag, tops=(.95, .98, .98), qmin=.8); fee = .05 * p.q * (1 - p.q); p["ret"] = np.where(p.won > 0, 1 - p.q - fee, -.89 * p.q - fee) / p.q
    print("signal", lag, "s old:", len(p), "buys, %+.2f%%" % (100 * p.ret.mean()))
    for k, v in p.groupby(pd.cut(p.q, [.79, .85, .9, .93, .95, .97, .975, .985]), observed=True): print(f"   {k.left:.3f}-{k.right:.3f}: {len(v):4d} lost {(v.won == 0).sum():3d} (priced {(1 - v.q).sum():5.1f}) {100 * v.ret.mean():+.2f}% (t {v.ret.mean() / v.ret.std() * len(v) ** .5:+.1f})")
    v = p[p.q <= .97]; print(f"   without anything over 97c: {len(v)} buys {100 * v.ret.mean():+.2f}%, sum {v.ret.sum():.1f} against {p.ret.sum():.1f} stakes")
