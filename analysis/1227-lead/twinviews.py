"""How long do cheap offers stay, and how good were the buys five minutes and an hour later?  On the server in ~/polymarket-terminal (read only).   twinviews.py [HOURS] [FROM HOW MANY CENTS]
Reads the minute views of polysim-twins (what Kalshi says, Polymarket's best bid and offer) and the fills in telemetry.jsonl."""
import collections, gzip, json, statistics as st, sys, time
from pathlib import Path
from polysim.slow import fee_of
from polysim.twins import KINDS
H = float(sys.argv[1]) if len(sys.argv) > 1 else 24; C = float(sys.argv[2]) / 100 if len(sys.argv) > 2 else 0.04; F = Path("data/paper-twins"); T0 = time.time() - 3600 * H
import re
kind = lambda e: next((k for k, v in KINDS.items() if re.match(v.slug, e)), "?"); RATE = collections.defaultdict(lambda: 0.01, gas=0.05)
S = collections.defaultdict(list); n = 0        # (event, name, side) -> [minute, edge, dollars offered, ask, bid, worth]
for f in sorted(F.glob("views-*.jsonl.gz")):
    try:
        for line in gzip.open(f, "rt"):
            r = json.loads(line)
            if r["ts"] < T0: continue
            n += 1
            for e, rows in r["views"]:
                k = kind(e)
                for name, c, bid, ask in rows:
                    for yes in (True, False):
                        a = ask if yes else bid and [1 - bid[0], bid[1]]; b = bid if yes else ask and [1 - ask[0], ask[1]]
                        if not c: continue
                        worth = (c[0] if yes else 1 - c[0]) * (1 - KINDS[k].doubt); edge = worth - a[0] - fee_of(a[0], RATE[k]) if a and c[2] - c[1] <= 0.1 and 0.02 <= a[0] <= 0.97 else -1.0
                        S[e, name, yes].append((r["ts"], edge, a[0] * a[1] if a else 0.0, a[0] if a else None, b[0] if b else None, worth))
    except EOFError: pass
print(n, "minutes of views,", len(S), "sides")
spells = collections.defaultdict(list)
for (e, name, yes), v in S.items():
    run = []
    for x in v + [(9e18, -1.0, 0, None, None, 0)]:
        if x[1] >= C: run.append(x)
        elif run: spells[kind(e)].append((len(run), st.median(y[2] for y in run), max(y[1] for y in run))); run = []
for k, v in spells.items():
    d = sorted(x[0] for x in v); print(f"  {k:6s} {len(v):4d} times cheap by {100 * C:.0f}c, seen for {d[len(d) // 2]} minutes (half), {d[int(.9 * len(d))]} (nine of ten), once only {100 * sum(x == 1 for x in d) / len(d):.0f}%; offered ${st.median(x[1] for x in v):.0f} in the middle")
buys = collections.defaultdict(list)
for line in open(F / "telemetry.jsonl"):
    r = json.loads(line)
    if r["type"] != "fill" or r["side"] != "BUY" or r["ts"] / 1000 < T0: continue
    m, t, p = r["market_info"], r["ts"] / 1000, r["price_u"] / 1e6; v = S.get((m["event"], m["name"], r["asset"] == m["yes"]), [])
    after = lambda s: next((x for x in v if x[0] >= t + s), None); a, b = after(300), after(3600)
    buys[r["bot_id"], m["kind"]].append((r["size_u"] / 1e6 * p, r["edge"], a and a[4] is not None and a[4] - p, a and a[5] - p, b and b[5] - p))
mean = lambda x: f"{100 * st.mean(x):+5.1f}c ({len(x)})" if x else "   -  "
print("buys: edge when bought | five minutes later: best bid less price paid, worth by Kalshi less price paid | worth an hour later")
for (b, k), v in sorted(buys.items()): print(f"  {b:3s} {k:6s} {len(v):3d} for ${sum(x[0] for x in v):6.0f} | {mean([x[1] for x in v])} | {mean([x[2] for x in v if x[2] not in (None, False)])} {mean([x[3] for x in v if x[3] is not None])} | {mean([x[4] for x in v if x[4] is not None])}")
