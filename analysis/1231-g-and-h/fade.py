"""Has the hourly gap faded?  Per NY day: how big and how frequent are the gaps between our chance and the market's price, and how much of a gap does the market close afterwards (Bitcoin's own moves taken out)?"""
import numpy as np, pandas as pd
A = pd.read_pickle("out/hb-1h.pkl").dropna(subset=["win"]).sort_values(["start", "ts"]); A["mid"] = (A.b1p + A.a1p) / 2; A["spr"] = A.a1p - A.b1p; A = A[(A.left > 4) & (A.left < 50) & A.mid.between(.03, .97) & (A.spr < .12)]
A["gap"] = A.fu - A.mid; A["day"] = pd.to_datetime(A.start - 18000, unit="s").dt.strftime("%m-%d"); g = A.groupby("start")
for k, s in ((1, 10), (6, 60), (30, 300)):
    A[f"d{k}"] = (g.mid.shift(-k) - A.mid) - (g.h.shift(-k) - A.h); t = (g.ts.shift(-k) - A.ts) / 1000; A.loc[(t - s).abs() > s * .3 + 5, f"d{k}"] = np.nan
A["g1"] = g.gap.shift(1); A["mid1"] = g.mid.shift(1)
A["ds"] = A["d30"]  # from the look 10 s after the gap was seen
A["buyup"] = A.fu - A.a1p - .01 * A.a1p * (1 - A.a1p); A["buydn"] = A.b1p - A.fu - .01 * A.b1p * (1 - A.b1p); A["best"] = np.where(A.up, A.buyup, A.buydn)
print("day   looks windows | spread  |gap|   share of looks where the side ahead is 2c+ / 5c+ too cheap | share of the gap the market closes in 10 s, 1 min, 5 min; in 5 min counted from 10 s later")
for d, x in list(A.groupby("day")) + [("until 28 Dec", A[A.day <= "12-28"]), ("29-31 Dec", A[A.day >= "12-29"])]:
    s = []
    for c, z in (("d1", "gap"), ("d6", "gap"), ("d30", "gap"), ("ds", "g1")):
        y = x.dropna(subset=[c, z]); b = (y[c] * y[z]).sum() / (y[z] ** 2).sum()
        w = y.assign(n=y[c] * y[z], m=y[z] ** 2).groupby("start")[["n", "m"]].sum(); e = np.sqrt(((w.n - b * w.m) ** 2).sum()) / w.m.sum(); s.append(f"{b:+.2f}±{e:.2f}")
    print(f"{d:12} {len(x):6} {x.start.nunique():4} | {100 * x.spr.mean():4.1f}c {100 * x.gap.abs().mean():4.1f}c  {100 * (x.best >= .02).mean():4.0f}% / {100 * (x.best >= .05).mean():3.0f}%  | {'  '.join(s)}")
