"""the bots' own settings on the past's real trades, bought at once and with patience: only once the side has been cheap at every trade for 75 s"""
import pandas as pd, numpy as np, heapq
A = pd.read_pickle("all.pkl"); A = A[A.won.notna() & (A.ts < A.close) & (A.k != "KXRT-BYA") & A.g.isin(["rain", "gas", "ships", "shippeak", "rotten"])].copy(); DOUBT = dict(rain=.01, gas=.01)
def run(kinds, edge=.04, usd=20., shares=200., event=200., last=0., sure=0, bank=1000., wait=0.):
    x = A[A.g.isin(kinds) & (A.high - A.low <= .1) & (A.c >= .02) & (A.c <= .97) & (A.ts < A.end - 300)].sort_values("ts"); f = (x.fs if sure else x.f) * (1 - x.g.map(DOUBT).fillna(0)); x = x.assign(edge=f - x.c - x.fee); x["ok"] = x.edge >= edge
    x["run"] = x.groupby(["slug", "l", "yes"]).ok.transform(lambda s: (~s).cumsum()); x = x[x.ok].copy(); x["st"] = x.groupby(["slug", "l", "yes", "run"]).ts.transform("first"); x = x[x.ts >= x.st + wait]
    if last: x = x[x.ts > x.end - 3600 * last]
    spent, had, ev, out, cash, due = {}, {}, {}, [], bank, []
    for r in x.itertuples():
        while due and due[0][0] <= r.ts: cash += heapq.heappop(due)[1]
        k = (r.slug, r.l, r.yes); cost = r.c + r.fee; u = min(usd - spent.get(k, 0), (shares - had.get(k, 0)) * cost, event - ev.get(r.slug, 0), cash, r.size * cost)
        if u < 5 * cost: continue
        n = u / cost; spent[k] = spent.get(k, 0) + u; had[k] = had.get(k, 0) + n; ev[r.slug] = ev.get(r.slug, 0) + u; cash -= u; heapq.heappush(due, (max(r.close, r.end) + (3 if r.g[:4] == "ship" else .5) * 86400, n * r.won)); out.append((r.g, r.slug, k, r.ts, r.close, n, u, n * r.won - u))
    return pd.DataFrame(out, columns="g slug side ts close n usd pn".split())
def show(name, b, d0=None):
    days = (b.close.max() - (d0 or b.ts.min())) / 86400; s = b.groupby("side").agg(u=("usd", "sum"), p=("pn", "sum")); e = b.groupby("slug").pn.sum(); w, l = s[s.p > 0], s[s.p <= 0]
    print(f"{name:34s} {len(s):4d} bets, ${b.usd.sum():6.0f}, {b.pn.sum():+6.0f} ({100 * b.pn.sum() / b.usd.sum():+4.0f}%), ${b.pn.sum() / days:+6.2f} a day, won {100 * len(w) / len(s):.0f}%, win {w.p.mean():+.0f} loss {l.p.mean():+.0f}, events {len(e)}, t {e.mean() / e.std() * len(e) ** .5:+.1f}"); return b.ts.min()
F = ["rain", "gas", "ships", "shippeak", "rotten"]; S = ["ships", "shippeak"]
for n, kw in (("q1 rain", dict(kinds=["rain"])), ("q2 gas", dict(kinds=["gas"])), ("q3 films", dict(kinds=["rotten"])), ("q4 ships", dict(kinds=S, last=140, event=150)), ("q5 all 2c", dict(kinds=F, edge=.02, event=100)), ("q6 all 4c $50", dict(kinds=F, usd=50, shares=500, event=200)), ("q7 sure 2c", dict(kinds=F, edge=.02, event=100, sure=1)), ("all 4c (q8's buys)", dict(kinds=F, event=100))):
    d0 = show(n + ", at once", run(**kw))
    for w in (75, 150): show(f"{'':10s} after {w} s", run(**kw, wait=w), d0)
