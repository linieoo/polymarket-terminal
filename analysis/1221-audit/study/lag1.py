"""Does the book follow the exchanges' nowcast late enough to matter? P1 features, 1 s grid."""
import pandas as pd, numpy as np
from scipy.stats import norm
H = pd.read_pickle("H1.pkl").sort_values(["start", "ts"])
H["sec"] = (H.ts // 1000).astype(int)
H = H.drop_duplicates(["start", "sec"], keep="last")
H["pf"] = norm.cdf((H.mean2 - H.k) / H.sd2)
g = H.groupby("start")
def sh(c, n): 
    s = g[c].shift(-n); q = g["sec"].shift(-n)
    return s.where((q - H.sec) == n)
for L in (1, 2, 3, 5, 10):
    H[f"dm{L}"] = H.up_mid - sh("up_mid", -L); H[f"dp{L}"] = H.pf - sh("pf", -L)
for h in (1, 2, 3, 5, 10, 30):
    H[f"f{h}"] = sh("up_mid", h) - H.up_mid
X = H[(H.secs_left > 30) & (H.secs_left < 295) & H.up_mid.between(.1, .9)]
print("rows", len(X))
print("corr of 1 s changes, nowcast fair at lag vs book mid:")
for lag in (-3, -2, -1, 0, 1, 2, 3):
    a = X.dp1; b = (sh("up_mid", lag) - sh("up_mid", lag - 1)).loc[X.index]
    ok = a.notna() & b.notna(); print("  mid change", lag, "s after", round(np.corrcoef(a[ok], b[ok])[0, 1], 3))
print("unpriced part of the last L s move -> next h s of the book")
for L in (2, 3, 5, 10):
    u = X[f"dp{L}"] - X[f"dm{L}"]
    row = []
    for h in (1, 3, 5, 10, 30):
        y = X[f"f{h}"]; ok = u.notna() & y.notna()
        b = np.polyfit(u[ok], y[ok], 1)[0]; row.append(f"h{h}: slope {b:+.2f} corr {np.corrcoef(u[ok], y[ok])[0,1]:+.2f}")
    print("L", L, "|", " | ".join(row))
u = X.dp3 - X.dm3
q = pd.cut(u, [-1, -.15, -.1, -.06, -.03, .03, .06, .1, .15, 1])
print(X.assign(q=q, won=(X.winner == "Up") * 1.).groupby("q", observed=True).agg(n=("f3", "size"), mid=("up_mid", "mean"), f1=("f1", "mean"), f3=("f3", "mean"), f10=("f10", "mean"), f30=("f30", "mean"), won=("won", "mean")).round(4).to_string())
