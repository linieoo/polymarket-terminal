import gzip, json, time
from collections import defaultdict
D = "/home/user/live28/experts/"; R = [json.loads(x) for x in gzip.open(D + "telemetry.jsonl.gz", "rt")]; ny = lambda t: time.strftime("%d %H:%M", time.gmtime(t - 5 * 3600))
V = []
for f in ("views-20261227.jsonl.gz", "views-20261228.jsonl.gz"):
    try:
        for x in gzip.open(D + f, "rt"): V.append(json.loads(x))
    except (EOFError, ValueError) as e: print(f, e)
last = {}; first = {}
for v in V:
    for k, t in v["tops"].items():
        last[k] = (v["ts"], t); first.setdefault(k, []).append((v["ts"], t))
print("views", len(V), ny(V[0]["ts"]), ny(V[-1]["ts"]), "tokens", len(last))
CUT = 1798415519000   # 27 Dec 23:51:59 UTC: the rule about falls
ST = {(r["bot_id"], r["asset"]): r for r in R if r["type"] == "settlement"}
pos = defaultdict(lambda: dict(buys=[], sells=[]))
for r in R:
    if r["type"] == "fill": pos[r["bot_id"], r["asset"]]["buys" if r["side"] == "BUY" else "sells"].append(r)
import collections
def value(b, a):
    p = pos[b, a]; c = sum(float(r["price_u"]) * r["size_u"] / 1e12 + float(r["fee"]) for r in p["buys"]); s = sum(float(r["price_u"]) * r["size_u"] / 1e12 - float(r["fee"]) for r in p["sells"]); n = sum(r["size_u"] for r in p["buys"]) / 1e6 - sum(r["size_u"] for r in p["sells"]) / 1e6
    if (b, a) in ST: return c, s + float(ST[b, a]["payout"]) - c, "settled"
    t = last.get(a); bid = t[1][0][0] if t and t[1][0] else 0.; ask = t[1][1][0] if t and t[1][1] else None; mid = (bid + ask) / 2 if ask else bid
    return c, s + n * bid - c, "sold" if n < 1 else "open", s + n * mid - c
def mid_at(a, ts):
    x = [t for s, t in first.get(a, []) if abs(s - ts) < 420]; return None if not x or not x[0][0] or not x[0][1] else (x[0][0][0] + x[0][1][0]) / 2
import sys
for b in [f"e{i}" for i in range(1, 13)]:
    out = {}
    for when in ("before", "after"):
        T = [(a, value(b, a)) for (bb, a), p in pos.items() if bb == b and p["buys"] and ((p["buys"][0]["ts"] < CUT) == (when == "before"))]
        out[when] = (len(T), sum(v[0] for _, v in T), sum(v[1] for _, v in T), sum(v[3] if len(v) > 3 else v[1] for _, v in T), sum(v[2] == "settled" for _, v in T))
    print(b, " | ".join(f"{w}: {n} sides, ${c:.0f}, {p:+.0f} at the bid, {m:+.0f} at the middle, {z} finished" for w, (n, c, p, m, z) in out.items()))
if len(sys.argv) > 1:
    b = sys.argv[1]
    for (bb, a), p in sorted(pos.items(), key=lambda x: x[1]["buys"][0]["ts"] if x[1]["buys"] else 0):
        if bb != b or not p["buys"]: continue
        r = p["buys"][0]; m = r["market_info"]; v = value(b, a); t = last.get(a); q = sum(x["size_u"] for x in p["buys"]) / 1e6; px = sum(x["price_u"] * x["size_u"] for x in p["buys"]) / 1e12 / q
        print(f"{ny(r['ts'] / 1000)} {m.get('kind', ''):9s} {m['slug'][:52]:52s} {'Yes' if a == m['yes'] else 'No ':3s} at {px:.3f} x {q:5.0f} expert {r['expert']:.3f} skill {r['skill']:.1f} age {r['age_h']:4.1f} h | now {t[1][0][0] if t and t[1][0] else None}/{t[1][1][0] if t and t[1][1] else None} {v[2]:7s} {v[1]:+6.1f}")
