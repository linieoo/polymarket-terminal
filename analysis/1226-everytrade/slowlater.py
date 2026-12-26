"""What each share the slow bots bought was worth later (middle of the book, and without the coin's own move), and at the end.  -> newout/slowbuys.pkl"""
import sys, numpy as np, pandas as pd, time
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); import tape
O = "newout"; R = pd.read_pickle(O + "/slowtape.pkl"); B = pd.read_pickle(O + "/buys.pkl"); P = pd.read_pickle(O + "/pos.pkl")
b = B[B.svc == "slow"].copy(); k = P[P.svc == "slow"].set_index(["bot", "asset"])[["win", "yes", "kind", "coin", "end", "slug", "tend"]]; k = k[~k.index.duplicated()]
b = b.join(k, on=["bot", "asset"], rsuffix="_p"); b["slug"] = b.slug.fillna(b.slug_p); b["t"] = b.ts / 1000; b["paid"] = b.px + b.fee / b.sh; b["left"] = (b.end - b.t) / 60
H = [.17, 1, 5, 15, 30, 60, 120]
new = {f"m{h:g}": np.full(len(b), np.nan) for h in H}; fr = {f"f{h:g}": np.full(len(b), np.nan) for h in H}; more = {c: np.full(len(b), np.nan) for c in ("t_fair", "t_bid", "t_ask", "t_age", "fair15", "tend_fair")}
for i, x in enumerate(b[["slug", "t", "yes", "paid"]].itertuples(index=False)):
    A = R.get(x.slug)
    if A is None: continue
    t = A[:, 0]; j = np.searchsorted(t, x.t) - 1
    if j < 0 or x.t - t[j] > 60: continue
    s = 1 if x.yes else -1; side = lambda v: v if x.yes else 1 - v
    more["t_fair"][i] = side(A[j, 2]); more["t_bid"][i] = side(A[j, 3]) if x.yes else 1 - A[j, 5]; more["t_ask"][i] = A[j, 5] if x.yes else 1 - A[j, 3]; more["t_age"][i] = x.t - t[j]
    for h in H:
        n = np.searchsorted(t, x.t + h * 60)
        if n >= len(t) or t[n] - x.t > h * 60 + 45: continue
        mid = side((A[n, 3] + A[n, 5]) / 2)
        if mid == mid: new[f"m{h:g}"][i] = 100 * (mid - x.paid); fr[f"f{h:g}"][i] = 100 * (mid - x.paid - s * (A[n, 7] - A[j, 7]))
for d in (new, fr, more):
    for c, v in d.items(): b[c] = v
b["endc"] = np.where(b.win.isna(), np.nan, 100 * ((b.win == True) - b.paid)); b["ahead"] = b.px >= .5
b.to_pickle(O + "/slowbuys.pkl"); print(len(b), "buys,", b.m5.notna().sum(), "with a price 5 minutes later")
