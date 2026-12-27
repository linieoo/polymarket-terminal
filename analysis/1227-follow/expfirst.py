"""The first hours of the e bots, on the server (read only): state, buys, results, what the experts bought.   expfirst.py [HOURS] [HOW MANY BUYS TO SHOW]"""
import json, sys, time
from collections import Counter, defaultdict
from pathlib import Path
D = Path.home() / "polymarket-terminal/data/paper-experts"; H = float(sys.argv[1]) if len(sys.argv) > 1 else 24; N = int(sys.argv[2]) if len(sys.argv) > 2 else 20; now = time.time(); since = (now - H * 3600) * 1000
R = [json.loads(x) for x in open(D / "telemetry.jsonl") if x.startswith("{")]; bots = {}; last = {}; F = defaultdict(list); S = defaultdict(list); C = Counter(); cost, back = defaultdict(float), defaultdict(float); paid = defaultdict(float)
for r in R:
    b = r.get("bot_id"); bots[b] = 1
    if r["type"] == "open_value": last[b] = r
    if r["type"] == "fill":
        k = (b, r["asset"]); usd = r["price_u"] * r["size_u"] / 1e12
        if r["side"] == "BUY": paid[k] += usd + float(r["fee"])
        else: S[b].append((r["ts"], usd - float(r["fee"]) - paid.pop(k, 0), r)); 
        if r["ts"] >= since and r["side"] == "BUY": F[b].append(r)
    if r["type"] == "settlement": S[b].append((r["ts"], float(r["payout"]) - paid.pop((b, r["asset"]), 0), r))
    if r["type"] == "missed" and r["ts"] >= since: C[b] += 1
sig = [json.loads(x) for x in open(D / "signals.jsonl")]; new = [x for x in sig if x["signal"][3] >= now - H * 3600]; two = [x for x in new if x["signal"][4] >= 2 and x["signal"][5] >= 10]; tok = lambda x: x["question"]["yes" if x["yes"] else "no"]
print(f"signals in {H:g} h: {len(new)} by wallets of 1+, {len(two)} by experts on {len({tok(x) for x in two})} sides:", dict(Counter(x["question"]["kind"] for x in two).most_common()))
got = {r["asset"] for r in F.get("e4", [])}; print("of these sides e4 bought", len(got & {tok(x) for x in two}))
for b in sorted(bots, key=lambda b: (len(b), b)):
    f, s, v = F[b], S[b], last.get(b, {}); print(f"{b:4s} buys {len(f):4d} for ${sum(r['price_u'] * r['size_u'] for r in f) / 1e12:6.0f}, missed {C[b]:3d}, finished {len(s):4d}: ${sum(x[1] for x in s):+7.2f}, won {sum(x[1] > 0 for x in s)}; cash {v.get('cash', 0):7.2f}, open {v.get('cost', 0):7.2f} worth {v.get('value', 0):7.2f}, all in all ${v.get('cash', 0) + v.get('value', 0) - 1000:+.2f}")
seen = set(); rows = sorted((r for f in F.values() for r in f), key=lambda r: -r["ts"])
for r in rows:
    if r["asset"] in seen or len(seen) >= N: continue
    seen.add(r["asset"]); m = r["market_info"]; print(f"  {(now - r['ts'] / 1000) / 60:4.0f} min ago {'yes' if r['asset'] == m['yes'] else 'no ':3s} at {r['price_u'] / 1e6:.3f} (expert {r['expert']:.3f}, {r['age_h']:4.1f} h before, skill {r['skill']:.1f}, {r['experts']:.0f} of them), ${r['price_u'] * r['size_u'] / 1e12:5.1f}, ends in {r['due_h'] / 24:5.1f} d, {m['kind']:9s} {m['event'][:46]} | {m['name'][:24]}")
