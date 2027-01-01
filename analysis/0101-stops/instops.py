"""On the server, read only: what our bots traded in the exact times of the stops (data/exchange.json), and what it made.   instops.py
Settled trades only, from the copies the dashboard keeps. Before 26 December every restart gave the fast bots fresh money, so this touches old curves only."""
import json, sys
from collections import defaultdict
from pathlib import Path
stops = [s for s in json.loads(Path("data/exchange.json").read_text())["stops"] if s[0] < 1798700000000]; D = Path("data")
per = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0]))
for p in [*sorted((D / "paper").glob("202612*/dashboard-rows.jsonl")), *sorted(D.glob("paper-*/dashboard-rows.jsonl"))]:
    if p.parent.parent.name == "paper" and not "20261215" <= p.parent.name[:8] <= "20261221": continue
    hit = defaultdict(list)
    with open(p, "rb") as fh:
        for l in fh:
            if b'"fill"' not in l and b'"settlement"' not in l: continue
            try: r = json.loads(l)
            except ValueError: continue
            k = (r.get("bot_id"), r.get("asset"))
            if r["type"] == "fill" and r.get("source") not in ("through", "queue", "print"):
                i = next((i for i, s in enumerate(stops) if s[0] < r["ts"] < s[1]), None)
                if i is not None: hit[k].append((i, r["side"], r["size_u"] / 1e6, r["price_u"] / 1e6, float(r.get("fee") or 0)))
            elif r["type"] == "settlement" and k in hit:
                for i, side, n, px, fee in hit.pop(k): x = per[k[0]][i]; x[0] += 1; x[1] += n * px; x[2] += ((1.0 if r["winner"] else 0.0) - px) * n * (1 if side == "BUY" else -1) - fee
    for k, xs in hit.items():
        for i, side, n, px, fee in xs: x = per[k[0]][i]; x[0] += 1; x[1] += n * px
rows = sorted(((sum(x[2] for x in v.values()), b, sum(x[0] for x in v.values()), sum(x[1] for x in v.values()), {stops[i][0]: round(x[2], 1) for i, x in v.items()}) for b, v in per.items()), key=lambda r: -abs(r[0]))
print(len(stops), "stops in December;", sum(r[2] for r in rows), "trades in them, together", round(sum(r[0] for r in rows), 2))
for usd, b, n, put, each in rows[:25]: print(f"  {b:8} {n:3} trades, ${put:6.0f}, made {usd:+8.2f}  {each}")
