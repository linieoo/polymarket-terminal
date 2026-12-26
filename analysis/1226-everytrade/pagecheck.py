"""Does every line of the page say what the record says?  python pagecheck.py data.json OUTDIR
Each fast bot's line (realized) against the money worked out from its own trades, at every point of the line."""
import sys, json, numpy as np, pandas as pd, time
d = json.load(open(sys.argv[1])); P = pd.read_pickle(sys.argv[2] + "/pos.pkl"); S = d["series"]; bad = []; n = 0
P = P[(P.svc == "fast") & ~P.open & P.pnl.notna()]
L = P.slug.str.extract(r"-(5m|15m|1h|4h)-(\d+)$"); end = (L[1].astype(float) + L[0].map({"5m": 300, "15m": 900, "1h": 3600, "4h": 14400})) * 1000
print(f"{P.tend.isna().sum()} positions without a settlement row of their own (markets still open when their run stopped): the window's end is used"); P["tend"] = P.tend.fillna(end + 60_000)
for b, g in P.groupby("bot"):
    if b not in S or not S[b]: bad.append((b, "no line")); continue
    w = g.groupby(["run", "slug"]).agg(t=("tend", "max"), p=("pnl", "sum")).dropna().sort_values("t"); t = w.t.to_numpy(); c = w.p.cumsum().to_numpy(); n += 1
    if not len(t): continue
    worst = 0; before = [v for ts, v in S[b] if ts < t[0] - 90_000]; c = c + (before[-1] if before else 0.0); first = before[-1] if before else 0.0  # the record here begins on 21 Dec, 20:22 UTC
    for ts, v in S[b]:
        if ts < t[0] - 90_000: continue
        # the page may count windows ending within the same seconds in another order: take the nearest value around that moment
        i0, i1 = np.searchsorted(t, ts - 90_000), np.searchsorted(t, ts + 90_000, "right"); q = [c[i - 1] if i else first for i in range(max(i0, 0), i1 + 1)]; worst = max(worst, min(abs(x - v) for x in q))
    if worst > 1: bad.append((b, round(worst, 2)))
print(n, "fast bots' lines checked, off by more than $1 somewhere:", bad)
