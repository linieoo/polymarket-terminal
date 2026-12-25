"""The same buys by kind of market and side, every offer counted once (one a market, side and 5 minutes), Thursday 09:13 UTC on, next to the first 53 hours."""
import numpy as np, pandas as pd
B = pd.read_pickle("buys.pkl"); B = B[B.liq == "taker"].copy(); B["fee1"] = B.fee / B.n; B["b5"] = B.ts // 300000; print("kinds:", B.kind.value_counts().to_dict())
A = B.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]).copy(); A["c"] = 100 * (A.won - A.p - A.fee1); A["gap"] = 100 * (A.fair - A.p - A.fee1)
def j(g):
    if len(g) < 5: return f"{len(g)} buys"
    m = g.c.mean(); se = np.sqrt(((g.c - m).groupby(g["T"]).sum() ** 2).sum()) / len(g); return f"{len(g):4d} buys in {g.slug.nunique():3d} markets, {g['T'].nunique():3d} ends: said {g.gap.mean():+5.1f}c, got {m:+5.1f}c (+-{se:4.1f}) = {g.c.sum() / (g.p + g.fee1).sum():+6.1f}%"
for k in ("1h", "4h", "strikes", "noon", "15m", "daily"):
    g = A[A.kind == k]
    if len(g): print(f"\n{k:8s} all     {j(g)}")
    for s in ("leading", "behind"):
        h = g[g.side == s]
        if len(h): print(f"{k:8s} {s:7s} {j(h)}")
        for c in ("btc", "eth", "sol", "xrp"):
            q = h[h.coin == c]
            if len(q) >= 12: print(f"            {c} {j(q)}")
print("\nall leading", j(A[A.side == "leading"])); print("all behind ", j(A[A.side == "behind"]))
A.to_pickle("offers.pkl")
