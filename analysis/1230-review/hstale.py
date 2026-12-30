"""Looks at which the hourly bots don't buy because the Chainlink price is over 3 s old (spot_stale): are the gaps there real?"""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review"); import hsim
A = hsim.A.copy(); H = A.groupby("start").h.last(); fee = lambda p: .01 * p * (1 - p)
A["ask"] = np.where(A.up, A.a1p, 1 - A.b1p); A["gap"] = A.win - A.ask - fee(A.ask); A["end_h"] = A.start.map(H); A["won"] = (A.res == A.up.astype(float)).astype(float); s = np.where(A.up, 1, -1)
A["pay"] = A.won - A.ask - fee(A.ask); A["hedged"] = A.pay - s * (A.end_h - A.h); A["size"] = np.where(A.up, A.a1s, A.b1s) * A.ask
a = A.spot_age_ms; print("age of the price, s, quantiles", (a.quantile([.5, .9, .95, .98, .99, .999]) / 1000).round(1).to_dict(), "| over 3 s:", round(100 * (a > 3000).mean(), 1), "% of looks,", A[a > 3000].start.nunique(), "windows")
Q = A[(A.left <= 50) & (A.left >= 7) & A.ask.between(.5, .98)]
def line(n, d):
    if not len(d): return print(n, "none")
    f = d.sort_values("ts").groupby("start").first(); t = f.hedged.mean() / (f.hedged.std(ddof=1) / np.sqrt(len(f))) if len(f) > 2 else 0
    print(f"{n:34s} {len(d):6d} looks, {len(f):3d} windows: first one hedged {100 * f.hedged.mean():+5.1f}c (t {t:+.1f}), gap {100 * f.gap.mean():.1f}c, offer ${f['size'].median():.0f}")
for lo, hi in ((0, 3000), (3000, 5000), (5000, 10000), (10000, 1e9)):
    for m, M in ((.02, .05), (.05, 1.)): line(f"age {lo / 1000:.0f}-{hi / 1000:.0f} s, gap {100 * m:.0f}-{100 * M:.0f}c", Q[(Q.spot_age_ms > lo) & (Q.spot_age_ms <= hi) & (Q.gap >= m) & (Q.gap < M)])
z = Q[Q.spot_age_ms > 3000]; print("days", pd.to_datetime(z.ts, unit="ms").dt.strftime("%d").value_counts().sort_index().to_dict()); print("lead price there?", z.spot_lead.notna().mean().round(2), " book age s", (z.book_age_ms.quantile([.5, .9]) / 1000).round(1).to_dict())
g = z.sort_values("ts"); run = (g.ts.diff() > 15000).cumsum(); L = g.groupby(run).ts.agg(lambda x: (x.max() - x.min()) / 1000); print("stretches", len(L), "lasting s", L.quantile([.5, .9, 1]).round(0).to_dict())
print("\nthe looks with late prices and 5c or more, and what the same share cost at the next looks")
Q = Q.sort_values("ts"); N = A.sort_values("ts")
for r in Q[(Q.spot_age_ms > 3000) & (Q.gap >= .05)].itertuples():
    n = N[(N.start == r.start) & (N.ts > r.ts)].head(3); b = N[(N.start == r.start) & (N.ts < r.ts)].tail(1); side = lambda x: x.a1p if r.up else 1 - x.b1p; win = lambda x: x.win if x.up == r.up else 1 - x.win
    print(pd.to_datetime(r.ts, unit="ms").strftime("%d %H:%M:%S"), f"left {r.left:4.1f} age {r.spot_age_ms / 1000:6.1f}s book {r.book_age_ms / 1000:5.1f}s | fair {r.win:.2f} ask {r.ask:.2f} (${r.size:.0f}) hedged {100 * r.hedged:+.0f}c | before", " ".join(f"{win(x):.2f}/{side(x):.2f}" for x in b.itertuples()), "| after", " ".join(f"{win(x):.2f}/{side(x):.2f} (+{(x.ts - r.ts) / 1000:.0f}s)" for x in n.itertuples()))
