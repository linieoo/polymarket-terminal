"""Does a coin come back after a jump, or go on? Two years of minutes: the next k minutes explained by the last m minutes, in units of what is normal for the hour.   coin.py COIN"""
import sys; sys.path.insert(0, "/home/user/slowcheck")
import numpy as np, pandas as pd
from volhist import series
c = sys.argv[1]; g, p = series(c); x = np.log(p); r = np.r_[0, np.diff(x)]
v = pd.Series(r ** 2).ewm(halflife=240).mean().values; sd = np.sqrt(v)  # normal minute, last hours
n = np.arange(3000, len(x) - 70, 5); day = (g[n] - 5 * 3600) // 86400
print(c, pd.to_datetime(g[0], unit="s"), "to", pd.to_datetime(g[-1], unit="s"), len(n), "moments")
def slope(a, b, d):
    a, b = a - a.mean(), b - b.mean(); s = (a @ b) / (a @ a); u = pd.Series(a * (b - s * a)).groupby(d).sum().values
    return s, s / (np.sqrt((u ** 2).sum()) / (a @ a))
print("slope of the next k on the last m minutes (t, clustered by day); -0.05 = 5 % of the move comes back")
rec = g[n] >= pd.Timestamp("2026-10-01").timestamp()
for m in (1, 2, 5, 10, 15, 30, 60):
    a = np.clip((x[n] - x[n - m]) / (sd[n - 1] * np.sqrt(m)), -6, 6); out = []
    for k in (5, 15, 30, 60):
        b = np.clip((x[n + k] - x[n]) / (sd[n - 1] * np.sqrt(k)), -6, 6); f = np.sqrt(k / m)
        s, t = slope(a, b, day); s2, t2 = slope(a[rec], b[rec], day[rec]); out.append(f"k={k:2d}: {s*f:+.3f} ({t:+.1f}), since Oct {s2*f:+.3f} ({t2:+.1f})")
    print(f"m={m:2d} | " + " | ".join(out))
print("after big moves: mean of the next k minutes in the direction of the move, in normal deviations of k minutes (t)")
for m in (2, 5, 15, 60):
    a = (x[n] - x[n - m]) / (sd[n - 1] * np.sqrt(m))
    for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 99)):
        w = (abs(a) >= lo) & (abs(a) < hi); o = []
        for k in (15, 30, 60):
            b = np.clip((x[n + k] - x[n]) / (sd[n - 1] * np.sqrt(k)), -6, 6) * np.sign(a); q = pd.Series(b[w]).groupby(day[w]); s = q.sum().values; e = np.sqrt(((s - b[w].mean() * q.size().values) ** 2).sum()) / w.sum()
            w2 = w & rec; o.append(f"k={k}: {b[w].mean():+.3f} ({b[w].mean()/e:+.1f}), since Oct {b[w2].mean():+.3f}")
        print(f"m={m:2d} |move| {lo}-{hi}: {w.mean():.3f} of the time | " + " | ".join(o))
