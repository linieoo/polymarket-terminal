"""The hourly rule (side ahead, 2c+ under the fair price) in the four coins on the slow bots' recorded books (22-26 Dec, every 5 s; from argv[1:] more tapes), results without the coin's own move."""
import sys, numpy as np, pandas as pd, time
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); import tape
KIND = sys.argv[1] if len(sys.argv) > 1 else "1h"
R = {}
for f in ["/home/user/et/newout/slowtape.pkl"] + sys.argv[2:]:
    for k, a in pd.read_pickle(f).items():
        if tape.kind(k)[1] == KIND: R[k] = a
print(len(R), "windows", {c: sum(tape.kind(k)[0] == c for k in R) for c in ("btc", "eth", "sol", "xrp")})
rows, bets = [], []
for k, A in R.items():
    c, e = tape.kind(k)[0], tape.end_of(k); t, S, f, b, bu, a, au, h = A.T; left = (e - t) / 60
    if left[-1] > 1.5: continue
    won = int(f[-1] > .5) if min(f[-1], 1 - f[-1]) < .2 else int((b[-1] + a[-1]) / 2 > .5)
    for side in (1, 0):
        fair = f if side else 1 - f; ask = a if side else 1 - b; usd = au if side else bu / np.maximum(b, 1e-3) * (1 - b); fee = .01 * ask * (1 - ask); gap = fair - ask - fee; sg = 1 if side else -1; raw = (won == side) - ask - fee; hd = raw - sg * (h[-1] - h)
        ok = (fair > .5) & (ask >= .5) & (ask <= .98) & (usd >= 5) & (left >= 4) & (left <= (50 if KIND == "1h" else 200)) & (gap >= -.01)
        rows.append(pd.DataFrame(dict(slug=k, coin=c, side=side, end=e, t=t[ok], left=left[ok], ask=ask[ok], gap=gap[ok], usd=usd[ok], raw=raw[ok], hd=hd[ok])))
X = pd.concat(rows, ignore_index=True)
def show(x, n):
    w = x.groupby("slug").agg(h=("hd", "mean"), r=("raw", "mean"), a=("ask", "mean")); k = len(w)
    if k > 4: print(f"  {n:22} {len(x):6} looks {k:4} windows  hedged {100 * w.h.mean():+6.2f}c (t {w.h.mean() / w.h.std() * k ** .5:+.1f}) = {100 * w.h.mean() / w.a.mean():+5.1f}%   raw {100 * w.r.mean():+6.2f}c (t {w.r.mean() / w.r.std() * k ** .5:+.1f})")
L1 = [(4, 40), (40, 50)] if KIND == "1h" else [(4, 60), (60, 120), (120, 200)]
for c in ("btc", "eth", "sol", "xrp"):
    print(c)
    for l0, l1 in L1:
        for lo, hi in ((-.01, .01), (.02, .03), (.03, .05), (.05, .07), (.07, .3)): x = X[(X.coin == c) & (X.left > l0) & (X.left <= l1) & (X.gap >= lo) & (X.gap < hi)]; show(x, f"{l0}-{l1} min, {100 * lo:.0f}-{100 * hi:.0f}c")
# the growing bet: quarter Kelly of $1,000, same side only, $20 additions
for l1 in ((40, 50) if KIND == "1h" else (120, 200)):
    for m in (.02, .05):
        print(f"growing bet, {100 * m:.0f}c+, from {l1} min left:", end=" ")
        for c in ("btc", "eth", "sol", "xrp"):
            x = X[(X.coin == c) & (X.left <= l1) & (X.gap >= m)].sort_values(["slug", "t"]); P = H = U = 0.; W = []
            for k, g in x.groupby("slug"):
                side, held, last, p, q = None, 0., -1e9, 0., 0.
                for r in g.itertuples():
                    side = r.side if side is None else side
                    if r.side != side or r.t < last + 10: continue
                    pr = r.ask + .01 * r.ask * (1 - r.ask); u = min(250., 250 * (r.gap / (1 - pr))) - held
                    if u < (20 if held else 5 * r.ask): continue
                    u = min(u, r.usd); held += u; last = r.t; p += u / pr * r.raw; q += u / pr * r.hd
                if held: W.append((held, p, q))
            W = np.array(W); 
            if len(W) > 2: print(f"{c} {len(W)} windows ${W[:, 0].mean():.0f} each, hedged {100 * W[:, 2].sum() / W[:, 0].sum():+.1f}% (t {W[:, 2].mean() / W[:, 2].std() * len(W) ** .5:+.1f}) raw ${W[:, 1].sum():+.0f}", end=" | ")
        print()
