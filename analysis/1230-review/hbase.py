"""Is a gap real, or is our own price late? Our fair price 10, 20, 30, 60 s after a gap was seen, against what the share cost; and the hedged result counted from the look 10 s later (so that a move that the market knew first isn't credited to us)."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review"); import hsim
A = hsim.A.sort_values(["start", "ts"]).reset_index(drop=True); H = A.groupby("start").h.last(); fee = lambda p: .01 * p * (1 - p); g = A.groupby("start")
A["fu"] = np.where(A.up, A.win, 1 - A.win)  # chance of Up
for k in (1, 2, 3, 6): A[f"f{k}"], A[f"h{k}"], A[f"t{k}"], A[f"a{k}"] = g.fu.shift(-k), g.h.shift(-k), g.ts.shift(-k), g.a1p.shift(-k); A[f"b{k}"] = g.b1p.shift(-k)
s = np.where(A.up, 1, -1); side = lambda x: np.where(A.up, x, 1 - x); A["ask"] = np.where(A.up, A.a1p, 1 - A.b1p); A["cost"] = A.ask + fee(A.ask); A["gap"] = A.win - A.cost; A["won"] = (A.res == A.up.astype(float)).astype(float); end = A.start.map(H)
A["raw"] = A.won - A.cost; A["hedged"] = A.raw - s * (end - A.h)
for k in (1, 2, 3, 6): A[f"later{k}"] = side(A[f"f{k}"]) - A.cost; A[f"mid{k}"] = side((A[f"a{k}"] + A[f"b{k}"]) / 2) - A.cost; A[f"hedged{k}"] = A.raw - s * (end - A[f"h{k}"])
Q = A[(A.left <= 50) & (A.left >= 7) & A.ask.between(.5, .98) & (A.spot_age_ms <= 3000)]
c = lambda x: f"{100 * x.mean():+5.1f} ({x.mean() / (x.std(ddof=1) / np.sqrt(x.notna().sum())):+4.1f})" if x.notna().sum() > 2 else "-"
print(f"{'gap':8s} windows | our price later less cost, c a share: +10 s, +20 s, +60 s | middle of the book +10 s, +60 s | raw | hedged from the buy, from +10 s, from +20 s")
for lo, hi in ((.02, .03), (.03, .05), (.05, .07), (.07, .10), (.10, 1.), (.02, .05), (.05, 1.), (.07, 1.)):
    f = Q[(Q.gap >= lo) & (Q.gap < hi)].groupby("start").first(); print(f"{100 * lo:.0f}-{100 * hi:.0f}c".ljust(8), f"{len(f):4d}  |", c(f.later1), c(f.later2), c(f.later6), "|", c(f.mid1), c(f.mid6), "|", c(f.raw), "|", c(f.hedged), c(f.hedged1), c(f.hedged2))
if __name__ == "__main__": pass
