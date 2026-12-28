"""every distinct side the bots bought (one entry a side and rule): price paid, our fair price, result"""
import gzip, json, sys, math, time
from collections import defaultdict
for name, groups in (("temps", {"w5 No 24h": ["w5"], "w6 Yes": ["w6"], "w7 No 8c": ["w7"], "w8 long shots": ["w8"], "w9 lows No": ["w9"], "w10 lows Yes": ["w10"], "w11": ["w11"], "w12": ["w12"], "all highs (w5-w8,w11,w12)": ["w5", "w6", "w7", "w8", "w11", "w12"], "all lows": ["w9", "w10"]}),
                     ("kalshi", {"level 4c k1": ["k1"], "fresh k2": ["k2"], "k3": ["k3"], "k4": ["k4"], "k5": ["k5"], "k7": ["k7"], "k8": ["k8"], "k11": ["k11"], "k12": ["k12"], "all": [f"k{i}" for i in range(1, 13)]})):
    R = [json.loads(x) for x in gzip.open(f"/home/user/live28/{name}/telemetry.jsonl.gz", "rt")]; W = {}
    for r in R:
        if r["type"] == "settlement": W[r["asset"]] = r.get("winner", float(r["payout"]) > 0)
    f = next(r for r in R if r["type"] == "fill" and r["side"] == "BUY"); print(name, {k: v for k, v in f.items() if k not in ("market_info", "asset", "market", "mode")})
    for g, bots in groups.items():
        S = {}
        for r in R:
            if r["type"] == "fill" and r["side"] == "BUY" and r["bot_id"] in bots: S.setdefault(r["asset"], (r["price_u"] / 1e6 + float(r["fee"]) / (r["size_u"] / 1e6), r.get("fair"), r["market_info"]))
        Z = [(c, f, W[a]) for a, (c, f, m) in S.items() if a in W]
        if not Z: continue
        n = len(Z); paid = sum(z[0] for z in Z); fair = sum(z[1] or 0 for z in Z); won = sum(z[2] for z in Z); sd = math.sqrt(sum(z[1] * (1 - z[1]) for z in Z if z[1])); op = sum(a not in W for a in S)
        print(f"  {g:28s} {n:4d} finished sides ({op} open): paid for {paid:5.1f} wins, we expected {fair:5.1f}, won {won:3d}  ({(won - paid) / sd if sd else 0:+.1f} sd over the price, {(won - fair) / sd if sd else 0:+.1f} sd over our own number)")
