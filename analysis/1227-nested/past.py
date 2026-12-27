"""Nested markets priced the wrong way round, in the real trades of 10,103 past events: within SEC seconds the easier market was bought for less than the harder one was sold for, fees paid.   past.py [SEC]"""
import gzip, json, sys
from collections import Counter, defaultdict
from datetime import datetime
import numpy as np, pandas as pd
from names import nested
SEC = int(sys.argv[1]) if len(sys.argv) > 1 else 60; T = pd.read_pickle("/home/user/spec/trades.pkl"); T = T[T.c.between(.002, .998) & (T.usd > .5)]; E = [json.loads(x) for x in gzip.open("/home/user/spec/events.jsonl.gz")]; V = pd.read_pickle("/home/user/spec/events.pkl").set_index("ev"); out = []; count = Counter(); N = {}
for i, e in enumerate(E):
    if len(e["m"]) < 2: continue
    k, o = nested(e["title"], [m[0] for m in e["m"]], datetime.fromisoformat(e["a"].replace("Z", "+00:00")) if e.get("a") else None)
    if not k: continue
    won = [e["m"][j][3][0] if e["m"][j][3] else None for j in o]
    if not all(a is None or b is None or a >= b for a, b in zip(won, won[1:])): continue      # not nested after all
    N[i] = (k, o)
T = T[T.ev.isin(N)]; print(len(N), "nested events,", len(T), "trades")
# what a taker's trade shows about the market's Yes: the offer (somebody bought Yes, or sold No) or the bid
yes = T.side == 0; buy = T.bought == 1; T = T.assign(offer=(yes & buy) | (~yes & ~buy), p=np.where(yes, T.c, 1 - T.c), sh=T.usd / T.c)
for ev, g in T.groupby("ev"):
    k, o = N[ev]; rate = {j: E[ev]["m"][j][6] for j in o}; g = g.sort_values("ts", kind="stable"); A = {j: x for j, x in g[g.offer].groupby("mk")}; B = {j: x for j, x in g[~g.offer].groupby("mk")}; count[k] += 1
    for x in range(len(o)):
        for y in range(x + 1, len(o)):
            a, b = A.get(o[x]), B.get(o[y])
            if a is None or b is None: continue
            ta, tb = a.ts.to_numpy(), b.ts.to_numpy(); lo = np.searchsorted(tb, ta - SEC); hi = np.searchsorted(tb, ta + SEC, side="right"); pa, pb = a.p.to_numpy(), b.p.to_numpy(); ra, rb = rate[o[x]], rate[o[y]]; ca = pa + ra * pa * (1 - pa); cb = pb - rb * pb * (1 - pb)
            for i in np.flatnonzero(hi > lo):
                j = lo[i] + int(np.argmax(cb[lo[i]:hi[i]])); gain = cb[j] - ca[i]
                if gain > .003: out.append((ev, o[x], o[y], ta[i], tb[j], pa[i], pb[j], gain, min(a.sh.to_numpy()[i], b.sh.to_numpy()[j]), a.w.to_numpy()[i], b.w.to_numpy()[j], y - x, k))
X = pd.DataFrame(out, columns="ev e h ta tb pa pb gain sh wa wb apart kind".split()); X["usd"] = X.gain * X.sh; X["cost"] = (1 - X.gain) * X.sh; X["slug"] = X.ev.map(V.slug); X.to_pickle("/tmp/conf/nested.pkl"); print(len(X), "pairs of trades the wrong way round within", SEC, "s; events", X.ev.nunique(), "| same wallet took both:", round((X.wa == X.wb).mean(), 3))
U = X.sort_values("gain", ascending=False).drop_duplicates(["ev", "e", "h", "ta"]).assign(slot=lambda d: d.ta // 600).sort_values("usd", ascending=False).drop_duplicates(["ev", "e", "h", "slot"]); print("one per pair and ten minutes:", len(U), "| profit $", round(U.usd.sum()), "on $", round(U.cost.sum()), "| over 2c:", (U.gain > .02).sum(), "$", round(U[U.gain > .02].usd.sum()), "| over 5c:", (U.gain > .05).sum(), "$", round(U[U.gain > .05].usd.sum()))
print(U.groupby("kind")[["usd", "cost"]].sum().round().to_dict(), "| by month:", U.groupby(pd.to_datetime(U.ta, unit="s").dt.strftime("%m")).usd.agg(["size", "sum"]).round().T.to_dict())
for _, r in U.sort_values("usd", ascending=False).head(25).iterrows(): print(f"  {pd.to_datetime(r.ta, unit='s'):%d %b %H:%M:%S} {r.gain * 100:5.1f}c x {r.sh:7.0f} = ${r.usd:6.0f}  {E[r.ev]['m'][r.e][0][:18]:18s} at {r.pa:.3f}, {E[r.ev]['m'][r.h][0][:18]:18s} sold at {r.pb:.3f}, {r.tb - r.ta:+4d} s {'same wallet' if r.wa == r.wb else ''} {r.slug[:60]}")
