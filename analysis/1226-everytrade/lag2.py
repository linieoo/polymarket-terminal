"""Within the same bot: do buys made while prices came late do worse?  python lag2.py OUTDIR"""
import sys, numpy as np, pandas as pd
O = sys.argv[1]; X = pd.read_pickle(O + "/fastbuys.pkl"); X = X.dropna(subset=["f90"]); X["late"] = X.f90 > 150; X["fam"] = X.bot.str.extract(r"^([a-z]+)")[0]
print("share of buys made in 10-second pieces with late prices (p90 > 150 ms):", round(X.late.mean(), 3))
def fe(d, col):
    d = d.dropna(subset=[col]); g = d.groupby("bot"); y = d[col] - g[col].transform("mean"); x = d.late.astype(float) - g.late.transform("mean")
    b = (x * y).sum() / (x * x).sum(); e = y - b * x; w = (x * e).groupby(d.run.astype(str) + d.slug.astype(str)).sum(); se = (w ** 2).sum() ** .5 / (x * x).sum(); return b, se, len(d)
for f, d in [("all", X)] + list(X.groupby("fam")):
    if d.late.sum() < 20: continue
    a, b = fe(d, "m5"), fe(d, "ret"); usd = (d[d.late].px * d[d.late].sh).sum(); n = d[d.late].sh.sum()
    print(f"{f:4} {a[2]:6d} buys, {d.late.mean():4.0%} late | late against on time, same bot: 5 s later {a[0]:+5.2f}c (t {a[0] / a[1]:+4.1f}), at the end {b[0]:+5.1f}c (t {b[0] / b[1]:+4.1f}) | in dollars after 5 s: {a[0] / 100 * n:+7.0f}, at the end {b[0] / 100 * n:+7.0f}")
print("\nby how late, all bots, difference to on-time buys of the same bot after 5 s")
for lo, hi in [(50, 100), (100, 150), (150, 300), (300, 600), (600, 1500), (1500, 1e9)]:
    d = X[(X.f90 <= 25) | ((X.f90 > lo) & (X.f90 <= hi))].copy(); d["late"] = d.f90 > 25; a = fe(d, "m5"); b = fe(d, "ret"); print(f"  {lo:5.0f}-{hi:<12.0f} {int(d.late.sum()):5d} buys {a[0]:+5.2f}c (t {a[0] / a[1]:+4.1f}), end {b[0]:+5.1f} (t {b[0] / b[1]:+4.1f})")
