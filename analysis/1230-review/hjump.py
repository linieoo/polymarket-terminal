"""Does a wide gap that opens all at once pay less than one that has been there or has grown? Past hourly trades (one row a print)."""
import numpy as np, pandas as pd
from hgap import A, hedged
def runs(a, wide=.05, thin=.02, l0=4, l1=50):
    """first print of a window and side with gap >= wide; for how long had the gap been >= thin at every print before, and what was it one print / 60 s before?"""
    a = a[(a.left <= 58) & (a.q >= .5) & (a.q <= .98)].sort_values(["market", "yes", "ts"], kind="stable"); g = a.groupby(["market", "yes"], sort=False)
    ok = a.edge >= thin; run = (~ok).groupby([a.market, a.yes], sort=False).cumsum(); st = a.ts.groupby([a.market, a.yes, run], sort=False).transform("first"); nx = np.where(ok, a.ts - st, np.nan)
    a = a.assign(since=nx, before=g.edge.shift(1), gapt=a.ts - g.ts.shift(1)); x = a[(a.edge >= wide) & (a.edge < .15) & (a.left >= l0) & (a.left <= l1) & (a["size"] * a.q >= 5)]
    return x.sort_values(["market", "ts"], kind="stable").groupby("market").head(1)
def show(n, x):
    if len(x) > 5: h = hedged(x); return f"{n} {len(x)}: {100 * h.mean():+.1f}% (t {h.mean() / h.std() * len(x) ** .5:+.1f}, raw {100 * (x.ret / x.q).mean():+.1f}%)"
    return f"{n} {len(x)}"
for name, L in A.items():
    for age in (1, 3):
        for wide in (.05, .03):
            x = runs(L[age], wide); s = x.since
            print(name, f"price {(0, 1, 2, 3, 5)[age]} s old, first print at {100 * wide:.0f}c+:", " | ".join([show("the gap was thin (<2c) at the print before", x[s <= 0]), show("2c+ for up to 1 min", x[(s > 0) & (s <= 60)]), show("1-5 min", x[(s > 60) & (s <= 300)]), show("5+ min", x[s > 300])]))
