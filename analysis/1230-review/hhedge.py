"""What decides whether an hourly buy is good?  Recorded books 22-30 Dec, results without Bitcoin's own move (the chance's delta times each 10 s move)."""
import numpy as np, pandas as pd
A = pd.read_pickle("/home/user/r30/out/hb-1h.pkl").dropna(subset=["win"]).copy(); A = A.sort_values(["start", "ts"]).reset_index(drop=True)
E = A.groupby("start").h.transform("last"); L = A.groupby("start").fu.transform("last")
rows = []
for side in (1, 0):
    x = A[["start", "ts", "left"]].copy(); x["side"] = side; x["ask"] = A.a1p if side else 1 - A.b1p; x["bid"] = A.b1p if side else 1 - A.a1p; x["sz"] = A.a1s if side else A.b1s; x["fair"] = A.fu if side else 1 - A.fu; x["ahead"] = A.up == bool(side)
    x["fee"] = .01 * x.ask * (1 - x.ask); x["gap"] = x.fair - x.ask - x.fee; sg = 1 if side else -1; x["won"] = (A.res == side).astype(float); x["raw"] = x.won - x.ask - x.fee; x["hret"] = x.raw - sg * (E - A.h); x["i"] = A.index
    g = x.groupby("start"); x["g1"] = g.gap.shift(1); x["g3"] = g.gap.shift(3); x["low3"] = np.minimum.reduce([x.gap] + [g.gap.shift(k) for k in (1, 2, 3)]); x["low6"] = np.minimum.reduce([x.gap] + [g.gap.shift(k) for k in range(1, 7)]); x["next"] = g.gap.shift(-1); x["mv"] = sg * 1e4 * (np.log(A["mean"]) - np.log(A.groupby("start")["mean"].shift(1)))
    rows.append(x)
X = pd.concat(rows, ignore_index=True); X.to_pickle("/home/user/r30/out/hx.pkl")
def show(x, n):
    """mean per look, error by window"""
    if len(x) < 5: return print(f"  {n:46} {len(x)} looks")
    w = x.groupby("start").agg(h=("hret", "mean"), r=("raw", "mean"), a=("ask", "mean")); k = len(w); print(f"  {n:46} {len(x):6} looks {k:4} windows  hedged {100 * w.h.mean():+5.2f}c a share (t {w.h.mean() / w.h.std() * k ** .5:+.1f}) = {100 * w.h.mean() / w.a.mean():+5.1f}%   raw {100 * w.r.mean():+5.2f}c (t {w.r.mean() / w.r.std() * k ** .5:+.1f})   gap {100 * x.gap.mean():.1f}c")
if __name__ == "__main__":
    B = X[(X.left >= 4) & (X.left <= 50) & (X.ask <= .98) & (X.ask >= .02) & (X["sz"] * X.ask >= 5)]
    print("all looks, side ahead:"); F = B[B.ahead & (B.ask >= .5)]
    for a, b in ((-1, -.03), (-.03, -.01), (-.01, .01), (.01, .02), (.02, .03), (.03, .05), (.05, .07), (.07, .1), (.1, 1)): show(F[(F.gap >= a) & (F.gap < b)], f"gap {100 * a:.0f} to {100 * b:.0f}c")
    print("side behind or under 50c:"); H = B[~(B.ahead & (B.ask >= .5))]
    for a, b in ((-.01, .01), (.01, .02), (.02, .03), (.03, .05), (.05, .07), (.07, .1), (.1, 1)): show(H[(H.gap >= a) & (H.gap < b)], f"gap {100 * a:.0f} to {100 * b:.0f}c")
    print("gap 2c+, side ahead: how long has it been there?"); G = F[F.gap >= .02]
    show(G[G.g1 < 0], "under 0 at the look before (10 s)"); show(G[(G.g1 >= 0) & (G.g1 < .02)], "0-2c at the look before"); show(G[(G.g1 >= .02) & (G.low3 < .02)], "10-30 s old"); show(G[(G.low3 >= .02) & (G.low6 < .02)], "30-60 s old"); show(G[G.low6 >= .02], "over a minute old")
    print("... and gone at the next look?"); show(G[G.next < 0], "gone 10 s later"); show(G[(G.next >= 0) & (G.next < .02)], "0-2c 10 s later"); show(G[G.next >= .02], "still 2c+ 10 s later")
    print("2c+, side ahead, by Bitcoin's move for our side in the 10 s before"); 
    for a, b in ((-99, -4), (-4, -1.5), (-1.5, 1.5), (1.5, 4), (4, 99)): show(G[(G.mv >= a) & (G.mv < b)], f"{a} to {b} bp")
