"""g8b's rule with a lower price limit (it waits for a cheaper offer instead of paying 98c), 1 Nov - 14 Dec, prices real takers paid; $250 flat, every third window."""
import numpy as np, pandas as pd, sys
sys.path[:0] = ["/home/user/ad/analysis/1221-night", "/home/user/audit/scripts"]; sys.argv = ["x", "5m"]
import sixwk as s
X, W, Z, Ls = s.prep("5m", 300)
for lag in (1, 2):
    print("signal", lag, "s old,", len(W), "windows")
    for n, k in (("g8b (to 98c)", dict(tops=(.95, .98, .98))), ("to 97c", dict(tops=(.95, .97, .97))), ("to 96c", dict(tops=(.95, .96, .96))), ("to 95c", dict(tops=(.95, .95, .95))), ("to 93c", dict(tops=(.93, .93, .93))), ("1.5c margin (g10)", dict(tops=(.95, .98, .98), edge=.015)), ("3c margin (g11)", dict(tops=(.95, .98, .98), edge=.03)), ("to 97c, 1.5c margin", dict(tops=(.95, .97, .97), edge=.015))):
        p = s.rule(X, W, Z, Ls, "", lag=lag, qmin=.8, **k).sort_values("start"); fee = .05 * p.q * (1 - p.q); r = np.where(p.won > 0, 1 - p.q - fee, -.89 * p.q - fee) / p.q * 250; e = np.cumsum(r); d = pd.Series(r).groupby(p.start.values // 86400).sum(); h = p.start.values < np.median(p.start.values)
        print(f"   {n:22} {len(p):4d} buys, lost {(p.won == 0).sum():3d} (priced {(1 - p.q).sum():5.1f}), {100 * r.mean() / 250:+.2f}% a buy (t {r.mean() / r.std() * len(r) ** .5:+.1f}), ${r.sum():+6.0f}, halves {r[h].sum():+.0f}/{r[~h].sum():+.0f}, deepest fall {(np.maximum.accumulate(e) - e).max():5.0f}, days up {100 * (d > 0).mean():.0f}%")
