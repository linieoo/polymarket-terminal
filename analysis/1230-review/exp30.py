"""Experts followed since 27 Dec on the real books noted every five minutes: where does the gain go?  taker at the offer, or a resting bid.  python exp30.py DIR"""
import gzip, json, sys, glob, bisect, collections, statistics as st, numpy as np, pandas as pd
D = sys.argv[1]; T = collections.defaultdict(list)
for f in sorted(glob.glob(D + "/views-*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        try: r = json.loads(l)
        except ValueError: continue
        for t, (b, a) in r["tops"].items(): T[t].append((r["ts"], b[0] if b else np.nan, a[0] if a else np.nan, b[1] if b else 0, a[1] if a else 0))
T = {k: np.array(sorted(v), float) for k, v in T.items()}; sig = [json.loads(x) for x in gzip.open(D + "/signals.jsonl.gz", "rt")]; now = max(v[-1, 0] for v in T.values()); print(len(T), "tokens", len(sig), "signals"); print({k: (v if not isinstance(v, dict) else {a: str(b)[:60] for a, b in v.items()}) for k, v in sig[-1].items()})
first = {}
for x in sorted(sig, key=lambda x: x["signal"][3]):
    w, p, usd, ts, sk, n = x["signal"]; q = x["question"]; tok = q["yes" if x["yes"] else "no"]; good = sk >= 2 and n >= 10; first.setdefault((tok, good), (ts, p, usd, sk, n, q.get("kind"), q.get("slug"), q["no" if x["yes"] else "yes"]))
R = []
for (tok, good), (ts, p, usd, sk, n, kind, slug, other) in first.items():
    if tok not in T: continue
    V = T[tok]; i = np.searchsorted(V[:, 0], ts)
    if i >= len(V) or V[i, 0] - ts > 900: continue
    t0, b, a = V[i, :3]; m = (b + a) / 2
    if not (b > 0 and a > 0) or a - b > .3: continue
    o = dict(good=good, kind=kind, slug=slug, tok=tok, ts=ts, p=p, usd=usd, sk=sk, n=n, b=b, a=a, m=m, spr=a - b)
    for h in (1, 3, 8, 24, 48):
        j = np.searchsorted(V[:, 0], ts + h * 3600); o[f"m{h}"] = (V[j, 1] + V[j, 2]) / 2 - m if j < len(V) and V[j, 0] - ts - h * 3600 < 1800 else np.nan
    o["last"] = (np.nan_to_num(V[-1, 1], nan=0) + np.nan_to_num(V[-1, 2], nan=1)) / 2 - m; o["seen_h"] = (V[-1, 0] - ts) / 3600
    R.append(o)
R = pd.DataFrame(R); R.to_pickle("/home/user/r30/out/exp30.pkl"); c = lambda x: f"{100 * x.mean():+5.1f}c (t {x.mean() / x.std() * len(x) ** .5:+.1f}, {len(x)})"
def show(x, n): print(f"{n:26} {len(x):4d} | spread {100 * x.spr.median():4.1f}c, offer over their price {100 * (x.a - x.p).median():+5.1f}c, middle over it {100 * (x.m - x.p).median():+5.1f}c | middle after 1 h {c(x.m1.dropna())}, 8 h {c(x.m8.dropna())}, 24 h {c(x.m24.dropna())}, 48 h {c(x.m48.dropna())}")
G = R[R.good]; show(G, "experts"); show(R[~R.good], "skill 1-2"); show(G[G.a <= G.p + .03], "experts, offer within 3c"); show(G[(G.a <= G.p + .03) & (G.m >= G.p - .05)], " .. and middle > -5c"); show(G[G.spr <= .02], "spread up to 2c"); show(G[(G.spr <= .02) & (G.a <= G.p + .03)], "  .. within 3c"); show(G[G.sk >= 2.5], "skill 2.5+"); show(G[G.usd >= 500], "$500+"); show(G[G.usd >= 2000], "$2,000+")
for k, x in sorted(G.groupby("kind"), key=lambda z: -len(z[1])):
    if len(x) >= 12: show(x, "  " + str(k))
for lo, hi in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1)): show(G[(G.p >= lo) & (G.p < hi)], f"  their price {lo}-{hi}")
