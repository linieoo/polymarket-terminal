"""Volatility and tails of (final TWAP - nowcast mean), any start second, whole week. Split by period."""
import numpy as np, pandas as pd
from scipy.optimize import minimize
Z = np.load("px.npz"); s0 = int(Z["s0"]); x = Z["tape"]; a = int(Z["a"]) // 1000; g = Z["g1"]
n = len(x); lx = np.log(x)
cs = np.concatenate([[0], np.nancumsum(x)]); bad = np.concatenate([[0], np.cumsum(np.isnan(x))])
def mean(i, j):  # mean of tape seconds i..j-1 (index arrays)
    ok = (i >= 0) & (j <= n); i2, j2 = np.clip(i, 0, n), np.clip(j, 0, n)
    v = (cs[j2] - cs[i2]) / np.maximum(j2 - i2, 1); return np.where(ok & (bad[j2] == bad[i2]), v, np.nan)
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .7)).mean().values
R = {f"{k}_{w}": rv(k, w) for k, w in ((1, 60), (1, 300), (5, 60), (10, 120), (10, 300), (10, 1500), (10, 5400), (30, 1500), (30, 5400))}
sec = a + np.arange(len(g)); i = sec - s0 - 2  # newest tape second surely received at time `sec`
use = np.arange(0, len(g), 3)
rows = []
for h in (10, 20, 30, 45, 60, 90, 120, 180, 240, 290):
    E = sec[use] + h - s0  # end index
    F = mean(E - 62, E - 2)
    now = sec[use] - s0
    clts = np.floor(g[use, 1] / 1000).astype(int) - s0  # newest second received
    st = E - 62; done_to = np.minimum(np.minimum(clts + 1, now), E - 2)
    done = np.clip(done_to - st, 0, 60)
    A = np.where(done > 0, mean(st, st + np.maximum(done, 1)), 0.0)
    lead = g[use, 4]; cl = g[use, 0]
    m2 = (done * A + (60 - done) * lead) / 60; m1 = (done * A + (60 - done) * cl) / 60
    rest = 60 - done; r = h - 2.0
    var = np.where(r > 60, r - 40, rest ** 3 / 10800)
    d = pd.DataFrame({"t": sec[use], "h": h, "e2": F - m2, "e1": F - m1, "px": cl, "w": var})
    for k, v in R.items(): d[k] = v[np.clip(i[use], 0, n - 1)]
    rows.append(d.dropna())
D = pd.concat(rows, ignore_index=True)
D["per"] = np.where(D.t < 1797524000, "P0", np.where(D.t < 1797670800, "P1", "P2"))
D.to_pickle("fitD.pkl"); print(D.groupby(["per", "h"]).size().unstack().to_string())
D["v1"] = .5 * D["1_60"] + .5 * D["1_300"]
D["v2"] = np.exp(-4.37 + .36 * np.log(D["10_300"]) + .39 * np.log(D["10_1500"]))
for nm in ("v1", "v2"):
    u = D.e2 / np.sqrt(D[nm] * D.px ** 2 * D.w + .16)
    print(nm, "std of the standardised error"); print(u.groupby([D.per, D.h]).std().unstack().round(2).to_string())
    print(" |u|>2.576 share"); print((u.abs() > 2.576).groupby([D.per, D.h]).mean().unstack().round(3).to_string())
