"""How many more takers per cent of a better price? Poisson with an own level for every market and side.   elastic.py"""
import numpy as np, pandas as pd, time
P = pd.read_pickle("minutes.pkl"); P = P[P.s.notna() & (P.s > 0)]; P["age"] = (P.t - pd.to_datetime(P.made, errors="coerce", utc=True).astype("int64") / 1e9) / 3600; P.loc[P.age < 0, "age"] = 1e5
P["k"] = P.groupby(["c", "side"]).ngroup(); P["x"] = 100 * P.s.clip(.001, .15); P["h"] = ((P.t // 3600) % 24).astype(int); P["vv"] = 100 * P.s / P.v
P = P.sort_values(["k", "t"]); hit = np.where(P.n > 0, P.t, np.nan); P["last"] = pd.Series(hit, index=P.index).groupby(P.k).ffill().groupby(P.k).shift(); P["since"] = (P.t - P["last"]).fillna(1e9)
def fit(D, col, y="n"):
    D = D[D.groupby("k")[y].transform("sum") > 0]; k, x, n = pd.factorize(D.k)[0], D[col].values, D[y].values.astype(float); N = np.bincount(k, n); b = 0.
    for _ in range(50):
        w = np.exp(b * x); S0, S1, S2 = np.bincount(k, w), np.bincount(k, w * x), np.bincount(k, w * x * x); g = (n * x).sum() - (N * S1 / S0).sum(); H = (N * (S2 / S0 - (S1 / S0) ** 2)).sum(); d = g / H; b += np.clip(d, -1, 1)
        if abs(d) < 1e-9: break
    w = np.exp(b * x); e = N / np.bincount(k, w); u = np.bincount(k, x * n) - np.bincount(k, w * x) * e; return b, np.sqrt((u ** 2).sum()) / H, int(n.sum()), D.c.nunique()
def show(name, D):
    b, se, n, m = fit(D, "x"); print(f"{name:58s} {n:5d} takes in {m:4d} markets | one cent wider: {100*(np.exp(b)-1):+6.1f} % takes (t {b/se:+.1f}); a price better by 1c on one side only: about x{np.exp(-b):.2f}")
show("all", P); Q = P[(P.age >= 24) & P.m.between(.1, .9)]; show("a day old or more, 10-90c (our markets)", Q); show("  no take in the 10 minutes before", Q[Q.since > 600]); show("  no take in the hour before", Q[Q.since > 3600]); show("  promise: v 5.5c or more", Q[Q.v >= 5.5]); show("  v under 5.5c", Q[Q.v < 5.5])
print("\nraw: takes per 1,000 market-side-hours by spread, against each market's own mean")
Q = Q.copy(); Q["mean"] = Q.groupby("k").n.transform("mean"); Z = Q[Q["mean"] > 0]
for lo, hi in ((0, 1.01), (1.01, 2.01), (2.01, 3.01), (3.01, 4.01), (4.01, 6.01), (6.01, 8.01), (8.01, 20)):
    g = Z[(Z.x > lo) & (Z.x <= hi)]; q = Q[(Q.x > lo) & (Q.x <= hi)]
    if len(g): print(f"  spread {lo:4.1f} to {hi:4.1f}c: {len(q)/60:7.0f} hours, {q.n.sum():5.0f} takes = {1000*q.n.sum()/(len(q)/60):6.1f} per 1,000 h; against the market's own mean x{g.n.sum()/g['mean'].sum():.2f}")
print("\nwhat the takers knew: the middle half an hour later, in their direction, cents (after the take; + = the maker lost that much more than the half spread earned)")
T = Q[(Q.n > 0) & Q.later.notna()].copy(); T["l"] = 100 * T.later; T["net"] = T.l - T.x / 2
for lo, hi in ((0, 2.01), (2.01, 4.01), (4.01, 6.01), (6.01, 20)):
    g = T[(T.x > lo) & (T.x <= hi)]
    if len(g) > 10:
        f = lambda c: (g[c].mean(), g.groupby("event")[c].sum().sub(g[c].mean() * g.groupby("event")[c].size()).pow(2).sum() ** .5 / len(g))
        print(f"  spread {lo:4.1f} to {hi:4.1f}c: {len(g):4d} takes in {g.event.nunique():3d} events | the middle moved {f('l')[0]:+5.2f}c (±{f('l')[1]:.2f}) their way | maker at the best price: {-f('net')[0]:+5.2f}c a share (±{f('net')[1]:.2f})")
