"""Does the price go the experts' way? From the best bid and offer the e bots note every five minutes, free of the test's trap (read only, on the server).   expviews.py [HOURS]"""
import gzip, json, sys, time
from pathlib import Path
import statistics as st
D = Path.home() / "polymarket-terminal/data/paper-experts"; H = float(sys.argv[1]) if len(sys.argv) > 1 else 48; now = time.time(); T = {}
for f in sorted(D.glob("views-*.jsonl.gz")):
    for line in gzip.open(f, "rt"):
        try: r = json.loads(line)
        except ValueError: continue
        if r["ts"] >= now - (H + 30) * 3600:
            for t, (b, a) in r["tops"].items(): T.setdefault(t, []).append((r["ts"], b and b[0], a and a[0]))
sig = [json.loads(x) for x in open(D / "signals.jsonl")]; first = {}
for x in sorted(sig, key=lambda x: x["signal"][3]): first.setdefault((x["question"]["yes" if x["yes"] else "no"], x["signal"][4] >= 2 and x["signal"][5] >= 10), x)
def at(rows, t): return next((r for r in rows if r[0] >= t), None)
for name, good in (("experts (2+, 10+ questions)", True), ("others with skill 1 to 2", False)):
    R = []
    for (tok, g), x in first.items():
        w, p, usd, ts, sk, n = x["signal"]
        if g != good or ts < now - H * 3600 or tok not in T: continue
        a = at(T[tok], ts)
        if a and a[0] - ts < 900: R.append((p, a, {h: at(T[tok], ts + h * 3600) for h in (1, 3, 8, 23)}))
    if not R: print(name, "nothing yet"); continue
    have = [r for r in R if r[1][2]]; print(f"{name}: {len(R)} buys at {st.mean(r[0] for r in R):.3f} on average; offers right after: {sum(r[1][2] <= r[0] + .03 for r in have)} of {len(R)} within 3c of their price")
    for h in (1, 3, 8, 23):
        z = [(r[2][h][1] + r[2][h][2]) / 2 - (r[1][1] + r[1][2]) / 2 for r in have if r[2][h] and r[2][h][1] and r[2][h][2] and r[1][1]]; y = [r[2][h][1] - r[1][2] for r in have if r[2][h] and r[2][h][1] and r[1][2] <= r[0] + .03]
        if len(z) > 4: print(f"   {h:2d} h later ({len(z)}): middle {100 * st.mean(z):+.1f}c (t {st.mean(z) / (st.stdev(z) or 1) * len(z) ** .5:+.1f}); bid then less offer at the start, where that was within 3c: {100 * st.mean(y) if y else 0:+.1f}c ({len(y)})")
