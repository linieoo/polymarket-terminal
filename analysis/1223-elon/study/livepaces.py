"""The live days again with another pace (real bids and offers of every ten minutes from the bots' own records): 1 = ours, 0 = the market's own pace.   livepaces.py TELEMETRY [EVENT=RANGE ...]
EVENT=RANGE: what a market ended at that has not been settled yet. The first line per rule is the check: it must come near to what the bots really did."""
import json, sys, math, collections, time, numpy as np
from scipy.optimize import least_squares
from twopaces import chances, best
from rules import fee, hs
R = [json.loads(l) for l in open(sys.argv[1], "rb")]; M = [r for r in R if r["type"] == "marks"]; F = [r for r in R if r["type"] == "fill"]; S = [r for r in R if r["type"] == "settlement"]
info = {r["asset"]: r["market_info"] for r in F}; ev = {i["event"]: i for i in info.values()}; won = dict(a.split("=") for a in sys.argv[2:])
for r in S:
    i = info.get(r["asset"])
    if i and r["winner"] and r["asset"] == i["yes"]: won[i["event"]] = i["name"]
H = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t / 1000 - 18000))
def low(n): return int(n[:-1]) if n.endswith("+") else 0 if "<" in n else int(n.split("-")[0])
rows = []; seen = {}; since = {}
for m in M:
    for e, (n, x) in m["markets"].items():
        if e not in ev or "tweets-december-2026" in e: continue
        if seen.get(e) != n: seen[e] = n; since[e] = m["ts"]
        rows.append(dict(ts=m["ts"], e=e, n=n, x=x, left=(ev[e]["end"] * 1000 - m["ts"]) / 3.6e6, start=ev[e]["start"] * 1000, quiet=(m["ts"] - since[e]) / 6e4))
K = max(len(r["x"]) for r in rows); L = np.full((len(rows), K), 1e7); P = np.zeros((len(rows), K)); Q = np.zeros((len(rows), K))
for j, r in enumerate(rows):
    k = len(r["x"]); L[j, :k] = [low(a[0]) - r["n"] for a in r["x"]]; p = np.array([a[1] for a in r["x"]]); P[j, :k] = p / max(p.sum(), 1e-9)
    q = np.array([((a[2] or 0.) + (a[3] if a[3] is not None else 1.)) / 2 if (a[2] or a[3] is not None) else 0. for a in r["x"]]); Q[j, :k] = q / max(q.sum(), 1e-9)
z = np.zeros((len(rows), 2)); g = None
for j, r in enumerate(rows):
    f = lambda v: (chances(np.exp(v[:1]), np.exp(v[1:]), L[j:j + 1]) - P[j:j + 1])[0]; mid = (P[j] * np.clip(L[j] + 10, 0, 3000)).sum(); u = least_squares(f, [math.log(max(mid, .5)), math.log(.08)], bounds=([-4, -7], [8, 3])); z[j] = u.x
mu, ph = np.exp(z).T; err = np.abs(chances(mu, ph, L) - P).max(1); hers = np.exp(best(lambda v: ((chances(np.exp(v), ph, L) - Q) ** 2).sum(1), -4., 8., len(rows)))
for r, a, b in zip(rows, mu, hers): r["mu"], r["hers"] = a, b
print(f"{len(rows)} looks, our chances met within {np.percentile(err, 50):.4f} (99%: {np.percentile(err, 99):.3f}); ours / the market's number of posts left:", {w: [f"{np.median([r['mu'] / r['hers'] for r in rows if w in r['e'] and a <= (r['ts'] - rows[0]['ts']) / 864e5 < a + 1]):.2f}" for a in range(3)] for w in ("musk", "trump")})
def replay(who, th, rel, out, w, assumed=False):
    p = chances(np.exp(w * np.log(mu) + (1 - w) * np.log(hers)), ph, L); pos = {}; cheap = {}; rich = {}; made = paid = 0.; nb = ns = 0; last = {}; way = collections.Counter()
    for j, r in enumerate(rows):
        if who not in r["e"]: continue
        for i, (name, _, bid, ask, usd) in enumerate(r["x"]):
            if bid or ask is not None: last[r["e"], name] = ((bid or 0.) + (ask if ask is not None else 1.)) / 2
            for yes in (True, False):
                k = (r["e"], name, yes); f = p[j, i] if yes else 1 - p[j, i]
                if assumed:  # the prices the past tests assume: the middle and a usual spread
                    q = last.get((r["e"], name)); q = q if yes or q is None else 1 - q; h = None if q is None else float(hs(np.array([q]), r["ts"] / 1000, r["start"] / 1000)[0]); a, b = (None, None) if q is None else (q + h, q - h)
                else: a = ask if yes else (1 - bid if bid else None); b = bid if yes else (1 - ask if ask is not None else None)
                if k in pos:
                    ok = out is not None and pos[k] and b and .001 < b < .999 and b - fee(b) >= f + out; rich[k] = rich.get(k, r["ts"]) if ok else None
                    if not ok: rich.pop(k, None)
                    elif r["ts"] - rich[k] >= 29 * 6e4 and r["quiet"] >= 20 and r["left"] >= 1: sh, c = pos[k]; made += sh * (b - fee(b) - c); ns += 1; pos[k] = None
                    continue
                ok = a and .001 < a < .995 and f - (a + fee(a)) >= max(th, rel * (a + fee(a))) and r["left"] >= 1 and r["ts"] >= r["start"] - 36 * 3.6e6
                if not ok: cheap.pop(k, None); continue
                cheap.setdefault(k, r["ts"])
                if r["ts"] - cheap[k] >= 29 * 6e4 and r["quiet"] >= 20: c = a + fee(a); sh = min(20 / c, 200); pos[k] = (sh, c); paid += sh * c; nb += 1
    over = held = 0.
    for (e, name, yes), v in pos.items():
        if not v: continue
        sh, c = v
        if e in won: over += sh * (((name == won[e]) == yes) - c)
        else: q = last[e, name]; held += sh * ((q if yes else 1 - q) - c)
    return f"{nb:3d} buys ${paid:4.0f}, {ns:2d} sales {made:+5.0f} | ended {over:+5.0f} | open at the middle {held:+5.0f} | together {made + over + held:+5.0f}"
print("known ends:", {k[-24:]: v for k, v in won.items()})
for nm, a in (("3c, held (t1, t6)", (.03, 0., None)), ("1c and 25%, sold at +5c (t9, t10)", (.01, .25, .05))):
    for who in ("musk", "trump"):
        print(f"{nm:36s}{who:6s}1.00  {replay(who, *a, 1., True)}   <- at the prices the past tests assume")
        for w in (1., .75, .5, .25, 0.): print(f"{nm if w == 1 else '':36s}{who:6s}{w:4.2f}  {replay(who, *a, w)}")
