"""h rule on past trades: which part of it earns (first print per window at each threshold), direction taken out; both periods."""
import numpy as np, pandas as pd
S = {"old": pd.read_pickle("/home/user/audit/slow/oos-h-btc.pkl"), "new": pd.read_pickle("/home/user/audit/slow/hc.pkl")}
def first(a, l0, l1, q0, q1, m, m1=.15): return a[(a.left >= l0) & (a.left <= l1) & (a.q >= q0) & (a.q <= q1) & (a.edge >= m) & (a.edge < m1) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable").groupby("market").head(1)
def st(X, w=None):
    r = np.concatenate([((x.ret - .91 * (x.ret - x.hret)) / x.q).values * (1 if w is None else w(x).values) for x in X]); raw = np.concatenate([(x.ret / x.q).values for x in X])
    n = len(r) / len(X); x = X[1]; h = ((x.ret - .91 * (x.ret - x.hret)) / x.q * (1 if w is None else w(x))).values
    return f"{n:5.0f} {100 * r.mean():+5.1f}% (t {h.mean() / h.std() * np.sqrt(len(h)):+4.1f}) raw {100 * raw.mean():+5.1f}%"
print("rule".ljust(44), *[k.ljust(40) for k in S])
for name, k in {"h3: 7-50 min, 50-98c, 2c+": (7, 50, .5, .98, .02), "h4: 3c+": (7, 50, .5, .98, .03), "h6: 5c+": (4, 50, .5, .98, .05), "2-3c only": (7, 50, .5, .98, .02, .03), "3-5c only": (7, 50, .5, .98, .03, .05), "5c+ only": (7, 50, .5, .98, .05), "50-60c": (7, 50, .5, .6, .02), "60-75c": (7, 50, .6, .75, .02), "75-90c": (7, 50, .75, .9, .02), "90-98c": (7, 50, .9, .98, .02), "7-15 min left": (7, 15, .5, .98, .02), "15-30 min": (15, 30, .5, .98, .02), "30-50 min": (30, 50, .5, .98, .02), "7-30 min, 3c+": (7, 30, .5, .98, .03), "behind 5-50c, 4c+": (7, 50, .05, .5, .04), "behind 5-30c, 4c+": (7, 50, .05, .3, .04), "behind 30-50c, 4c+": (7, 50, .3, .5, .04)}.items():
    print(name.ljust(44), *[st([first(a, *k) for a in A]).ljust(40) for A in S.values()])
