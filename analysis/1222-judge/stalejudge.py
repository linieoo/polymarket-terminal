"""Do buys go wrong when the picture of the market is old? Reads the list of stalefills.py.

    python stalejudge.py stalefills.csv.gz

Taker buys only, cents a share after the fee: worth 5 s and 30 s later (middle of the book) and at the end, by the age of the newest market message at the order (`stale`), by how late that message had come (`delay`) and by how far
under its limit the fill was. Fills of all bots in one window count as one event."""
import sys

import numpy as np
import pandas as pd

F = pd.read_csv(sys.argv[1], low_memory=False)
F["day"] = pd.to_datetime(F.ts, unit="ms").dt.strftime("%d")
F["fam"] = F.bot.str.extract(r"^(a1|[a-z]+)")[0]
B = F[(F.buy == 1) & (F.maker == 0) & F.stale.notna()].copy()
cost = B.price + B.fee / B.shares
for name, value in (("s5", B.w5), ("s30", B.w30), ("end", B.won)):
    B[name] = 100 * (value - cost)
B["better"] = 100 * (B.limit - B.price)


def cell(g, c):
    g = g[g[c].notna()]
    k = g.window.nunique()
    if k < 8:
        return f"{'-':>22s}"
    n = g.shares.clip(upper=200)
    m = (n * g[c]).sum() / n.sum()
    e = (n * (g[c] - m)).groupby(g.window).sum()
    return f"{m:+6.2f} (±{np.sqrt((e**2).sum()) / n.sum():4.2f}, {k:4d} w)"


def table(name, X, column, edges):
    print(f"\n{name}: {len(X):,} buys in {X.window.nunique():,} windows, by {column}")
    for lo, hi in zip(edges[:-1], edges[1:]):
        g = X[(X[column] >= lo) & (X[column] < hi)]
        if len(g):
            print(f"  {lo:>6g} to {hi:<8g} {len(g):6,d} | 5 s {cell(g, 's5')} | 30 s {cell(g, 's30')} | end {cell(g, 'end')} | price {g.price.mean():.2f} better than limit {g.better.mean():+.1f}c")


AGE, LATE, BETTER = (-1e9, 100, 200, 300, 500, 700, 1000, 1500, 2100, 1e9), (-1e9, 50, 100, 200, 400, 700, 1000, 2000, 1e9), (-1e9, 0.5, 1.5, 3, 5, 10, 100)
print(F.groupby("day").size().to_dict(), "fills a day; orders without age", int((F.stale.isna()).sum()))
print("age of the picture at the order (ms), taker buys:", B.stale.describe(percentiles=[0.1, 0.5, 0.9, 0.99]).round(0).to_dict())
print("how late the newest message had come (ms):", B.delay.describe(percentiles=[0.1, 0.5, 0.9, 0.99]).round(0).to_dict())
for name, X in (("all bots", B), ("g bots", B[B.fam == "g"]), ("a1 family", B[B.fam == "a1"]), ("other bots", B[~B.fam.isin(["g", "a1"])])):
    table(name, X, "stale", AGE)
    table(name, X, "delay", LATE)
    table(name, X, "better", BETTER)
print("\nA pause at N ms: what the skipped and the kept buys earned at the end, g bots")
G = B[B.fam == "g"]
for limit in (200, 300, 400, 500, 700, 1000):
    for column in ("stale", "delay"):
        s, k = G[G[column] >= limit], G[G[column] < limit]
        print(f"  {column:5s} {limit:5d}: skipped {len(s):5d} 5 s {cell(s, 's5')} end {cell(s, 'end')} | kept {len(k):5d} 5 s {cell(k, 's5')} end {cell(k, 'end')}")
