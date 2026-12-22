"""f4e's rule on our own books outside 17-21 December: 15 to 17 Dec (first days on NEX) and since 21 Dec 20:22 UTC, from batch2.py's extracts in audit4/. Prints the same second, a second later, and what a share was worth 5 s later."""
import glob
import json
import sys

import numpy as np
import pandas as pd

W, D, FEE = "/home/user/audit/work/", "/home/user/audit/d/rt/audit4/", .05
off = pd.read_pickle(W + "off.pkl")
off = off[off.index.str.contains("-5m-") & off.final.notna() & off.k.notna()]
st = off.index.str.rsplit("-", n=1).str[1].astype(int)
K, R = pd.Series(off.k.values, st), pd.Series((off.final >= off.k).values, st)
for f in glob.glob(D + "tele-*.json"):
    for w, x in json.load(open(f))["wins"].items():
        if "-5m-" in w and x.get("winner") and x.get("k"):
            s = int(w.rsplit("-", 1)[1])
            K[s], R[s] = x["k"], x["winner"] == "Up"
K, R = K[~K.index.duplicated()], R[~R.index.duplicated()]


def book(F):
    F = F[F.series == "5m"].copy()
    F["k"] = F.k_official.fillna(F.start.map(K))
    F["w"] = F.start.map(R)
    F = F.dropna(subset=["k", "w", "spot", "a1p", "b1p"]).sort_values(["start", "ts"]).drop_duplicates(["start", "ts"])
    F["sec"] = 300 - F.secs_left
    F["lead"] = 1e4 * np.log(F.spot / F.k)
    up = F.lead > 0
    F["ask"], F["bid"] = np.where(up, F.a1p, 1 - F.b1p), np.where(up, F.b1p, 1 - F.a1p)
    F["win"] = (F.w.astype(bool) == up).astype(float)
    mid = (F.a1p + F.b1p) / 2
    out = []
    for _, g in F.groupby("start"):
        t, m, u = g.ts.values, mid[g.index].values if g.index.is_unique else ((g.a1p + g.b1p) / 2).values, (g.lead > 0).values
        a, b = g.a1p.values, g.b1p.values
        i1, i5 = np.searchsorted(t, t + 950), np.searchsorted(t, t + 4900)
        ok1, ok5 = i1 < len(t), i5 < len(t)
        i1, i5 = np.minimum(i1, len(t) - 1), np.minimum(i5, len(t) - 1)
        g = g.assign(nask=np.where(ok1, np.where(u, a[i1], 1 - b[i1]), np.nan), m5=np.where(ok5 & (t[i5] - t < 8000), np.where(u, m[i5], 1 - m[i5]), np.nan))
        out.append(g)
    return pd.concat(out)


def rule(X, lead, lo, hi, amin=.6, amax=.9):
    return X[(X.sec >= lo) & (X.sec <= hi) & (X.lead.abs() >= lead) & (X.ask >= amin) & (X.ask <= amax)].groupby("start").head(1)


def line(x, col="ask"):
    r = (x.win - x[col] - FEE * x[col] * (1 - x[col])).dropna()
    if len(r) < 4:
        return f"{len(r)} buys"
    c = x.loc[r.index, col] if x.index.is_unique else x[col].dropna()
    l5 = (x.m5 - x.ask - FEE * x.ask * (1 - x.ask)).dropna()
    return f"{len(r):4d} buys, won {x.win.mean():5.1%} at {c.mean():.3f}: {100 * r.mean():+5.2f}c (+-{100 * r.std() / len(r) ** .5:.1f}) | 5 s later {100 * l5.mean():+5.2f}c (+-{100 * l5.std() / len(l5) ** .5:.1f})"


if __name__ == "__main__":
    N = pd.read_pickle(W + "F4all.pkl")
    O = pd.read_pickle(W + "Fall.pkl")
    parts = {"15-17 Dec (new)": book(N[N.start < 1797523800].reset_index(drop=True)), "17-21 Dec (old)": book(O[["ts", "start", "series", "secs_left", "k_official", "spot", "b1p", "a1p"]].reset_index(drop=True)), "since 21 Dec 20:22 (new)": book(N[N.start > 1797800000].reset_index(drop=True))}
    parts["all"] = pd.concat(parts.values(), ignore_index=True)
    parts["both new parts"] = pd.concat([parts["15-17 Dec (new)"], parts["since 21 Dec 20:22 (new)"]], ignore_index=True)
    for name, lead, lo, hi in (("f4e", 5, 240, 280), ("f4g", 3, 240, 285), ("earlier", 5, 180, 239), ("7 bp", 7, 240, 280)):
        print(f"\n{name}: from {lead} bp, {lo}-{hi} s, ask 60-90c")
        for p, X in parts.items():
            x = rule(X, lead, lo, hi).reset_index(drop=True)
            print(f"  {p:26s} {X.start.nunique():5d} windows | same second {line(x)} | a second later {line(x[x.nask <= .92].reset_index(drop=True), 'nask').split(' | ')[0]}")
