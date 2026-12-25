"""All live offers of the slow bots 22 Dec 04:33 to 25 Dec 13:06 UTC, held to the end, one a market, side and 5 minutes: by day, kind, side."""
import json, gzip, orjson, sys, numpy as np, pandas as pd
A = pd.read_pickle("offers.pkl")[["bot", "slug", "coin", "kind", "T", "ts", "yes", "p", "fee1", "n", "fair", "won"]].copy()
W0 = json.load(open("/home/user/slowcheck/results.json")); W1 = json.load(open("results.json")); W = {**W0, **W1}
O = pd.read_pickle("/home/user/slowcheck/fills.pkl"); O = O[(O.liq == "taker")].copy(); O["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(O.slug, O.yes)]; O = O[O.won.notna()]
O["ts"] = (O.ts * 1000).astype("int64"); O["b5"] = O.ts // 300000; O = O.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]).rename(columns={"fee": "fee1"})[list(A.columns)]
O = O[O.ts < 1798103580000]; X = pd.concat([O, A], ignore_index=True); X["T"] = X["T"].astype(float); X["T"] = np.where(X["T"] > 1e11, X["T"] / 1000, X["T"])
X["side"] = np.where(X.p >= .5, "leading", "behind"); X["c"] = 100 * (X.won - X.p - X.fee1); X["gap"] = 100 * (X.fair - X.p - X.fee1); X["day"] = pd.to_datetime(X["T"] - 5 * 3600, unit="s").dt.strftime("%d %b")
X.to_pickle("all.pkl")
def j(g):
    if len(g) < 8: return f"{len(g):4d} buys"
    m = g.c.mean(); se = np.sqrt(((g.c - m).groupby(g["T"]).sum() ** 2).sum()) / len(g); return f"{len(g):4d} buys {g.slug.nunique():3d} mkts {g['T'].nunique():3d} ends {m:+5.1f}c (+-{se:4.1f}, t {m/se if se else 0:+.1f}) = {100*g.c.sum()/100/(g.p+g.fee1).sum():+6.1f}%"
if __name__ == "__main__":
    print(len(X), "offers,", X.slug.nunique(), "markets")
    for s in ("leading", "behind"):
        print(f"\n{s.upper()}: {j(X[X.side == s])}")
        for k in ("1h", "4h", "strikes", "noon", "15m"): print(f"  {k:8s} {j(X[(X.side == s) & (X.kind == k)])}")
        for d, g in X[(X.side == s) & (X.kind != "15m")].groupby("day"): print(f"    ends on {d} (NY), without 15m: {j(g)}")
    L = X[(X.side == "leading") & (X.kind != "15m")]
    print("\nLEADING, by the size of the gap")
    for lo, hi in ((-9, 2), (2, 3), (3, 4), (4, 6), (6, 10), (10, 99)): print(f"  {lo:3d} to {hi:2d}c: {j(L[(L.gap >= lo) & (L.gap < hi)])}")
    print("LEADING, by price")
    for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1)): print(f"  {100*lo:.0f}-{100*hi:.0f}c: {j(L[(L.p >= lo) & (L.p < hi)])}")
    print("LEADING, by coin")
    for c in ("btc", "eth", "sol", "xrp"): print(f"  {c}: {j(L[L.coin == c])}")
