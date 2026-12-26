"""Does a paper bot buy the same offer twice? A paper buy doesn't take the real offer away.  Every taker buy of the slow bots 22-25 Dec against the 5-second books."""
import sys, os, collections, bisect, numpy as np, pandas as pd, gzip, json, glob
B = pd.read_pickle("midout/slowbuys.pkl"); B = B[(B.liq == "taker")].sort_values("ts"); T = collections.defaultdict(list)
for f in sorted(glob.glob("/home/user/audit/d/slow1224/slow-books-*.gz")) + sorted(glob.glob("/home/user/audit/d/judge1225/slow-books-*.gz")) + sorted(glob.glob("/home/user/audit/d/noon1225/slow-books-*.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: r = json.loads(l)
            except ValueError: continue
            for k, (fa, b, bu, a, au) in r[2].items(): T[k].append((r[0], b, bu, a, au))
    except (EOFError, OSError): pass
for v in T.values(): v.sort()
print(len(T), "markets on tape")
def offer(slug, yes, t0, t1):
    """dollars offered on this side and its price at every look from t0 to t1"""
    v = T.get(slug, []); i, j = bisect.bisect_left(v, (t0,)), bisect.bisect_right(v, (t1, 9e9)); out = []
    for t, b, bu, a, au in v[i:j]: out.append((a, au) if yes else ((round(1 - b, 4), bu / b * (1 - b)) if b else (None, 0)))
    return out
rows = []
for (bot, slug, yes), g in B.groupby(["bot", "slug", "yes"]):
    prev = []
    # fills of one order come level by level: put fills of the same second together per price
    for ts, px, sh in zip(g.ts, g.px, g.sh):
        again = [(t, s) for t, p, s in prev if abs(p - px) < .0015 and 2000 < ts - t < 3600_000]; usd = px * sh; bad = 0.
        if again:
            o = offer(slug, yes, again[0][0] / 1000 - 6, ts / 1000)
            if o and all(p is not None and p <= px + .0015 for p, u in o):  # the offer never went away in between
                most = max(u for p, u in o if abs(p - px) < .0015) if any(abs(p - px) < .0015 for p, u in o) else 0; had = sum(s for t, s in again); bad = max(0., min(usd, had + usd - most))
        prev.append((ts, px, usd)); rows.append((bot, slug, yes, ts, usd, bool(again), bad))
R = pd.DataFrame(rows, columns="bot slug yes ts usd again bad".split()); g = R.groupby("bot").agg(buys=("usd", "size"), usd=("usd", "sum"), again=("again", "mean"), bad=("bad", "sum")); g["share"] = 100 * g.bad / g.usd; print(g[g.buys > 60].round(2).sort_values("share", ascending=False).to_string()); R.to_pickle("twice.pkl")
