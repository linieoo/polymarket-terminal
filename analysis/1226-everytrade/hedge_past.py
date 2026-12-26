"""Past month: long shots in the hourly strikes and favourites in the hourly windows, by hour. Do they balance each other?"""
import numpy as np, pandas as pd
P = pd.read_pickle("/home/user/slowcheck/pasthold.pkl"); P = P[P.rule == "4c"]; H = pd.read_pickle("/home/user/audit/slow/hc.pkl")[1]
def h_rule(m, l0=7, l1=50, n=1, usd=50.):
    x = H[(H.left >= l0) & (H.left <= l1) & (H.q >= .5) & (H.q <= .98) & (H.edge >= m) & (H.edge < .15) & (H["size"] * H.q >= 5)].sort_values(["market", "ts"], kind="stable").groupby("market").head(n); return (x.ret / x.q * usd).groupby(x["T"]).sum()
Hs = {"h3": h_rule(.02), "h4": h_rule(.03), "h6-like (5c, one buy)": h_rule(.05)}
s = lambda v: f"{v.sum():+7.0f} t {v.mean() / v.std() * len(v) ** .5:+4.1f}"
def dd(v): c = v.cumsum(); return (c - c.cummax()).min()
for test in ("first", "late", "against"):
    g = P[(P.test == test) & (P.kind == "hourly strikes")]
    L = {"long shots 15-30c": g[g.q < .3], "behind 15-50c": g[g.q < .5], "both sides": g, "ahead": g[g.q >= .5]}
    for n, x in L.items():
        a = x.groupby("T").pnl.sum()
        for hn, h in Hs.items():
            idx = pd.RangeIndex(int(max(P["T"].min(), h.index.min())) // 3600 * 3600, int(P["T"].max()) + 3600, 3600); A = a.reindex(idx).fillna(0); B = h.reindex(idx).fillna(0); w = B.std() / A.std(); c = A * w + B
            day = lambda v: v.groupby(v.index // 86400).sum()
            print(f"{test:8}{n:18} {s(A)} | {hn:22} {s(B)} | correlation {np.corrcoef(A, B)[0, 1]:+.2f}, by day {np.corrcoef(day(A), day(B))[0, 1]:+.2f} | in its 50 worst hours ({B.sort_values()[:50].sum():+.0f}) the strikes made {A[B.sort_values().index[:50]].sum() * w:+.0f} | together t {c.mean() / c.std() * len(c) ** .5:+4.1f}, deepest fall {dd(B):.0f} alone, {dd(c) / 2:.0f} half and half")
