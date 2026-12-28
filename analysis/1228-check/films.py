import gzip, json, time
from collections import defaultdict
D = "/home/user/live28/twins/"; R = [json.loads(x) for x in gzip.open(D + "telemetry.jsonl.gz", "rt")]; ny = lambda t: time.strftime("%d %H:%M", time.gmtime(t - 5 * 3600))
S = {(r["bot_id"], r["asset"]): r for r in R if r["type"] == "settlement"}; B = defaultdict(list)
for r in R:
    if r["type"] == "fill" and r["side"] == "BUY": B[r["market_info"]["event"], r["market_info"]["name"], r["asset"] == r["market_info"]["yes"]].append(r)
import sys
KIND = sys.argv[1]; tot = defaultdict(lambda: [0, 0.])
for (e, n, y), L in sorted(B.items()):
    if L[0]["market_info"]["kind"] != KIND: continue
    f = sorted({r["bot_id"] for r in L}); c = sum(r["price_u"] * r["size_u"] for r in L) / 1e12; q = sum(r["size_u"] for r in L) / 1e6; s = next((S[r["bot_id"], r["asset"]] for r in L if (r["bot_id"], r["asset"]) in S), None); won = None if s is None else float(s["payout"]) > 0
    print(f"{ny(min(r['ts'] for r in L) / 1000)}-{ny(max(r['ts'] for r in L) / 1000)[3:]} {e[:44]:44s} {n:12s} {'Yes' if y else 'No ':3s} at {c / q:.2f} (fair {sum((r.get('fair') or 0) for r in L) / len(L):.2f}) ${c:6.1f} by {','.join(f):24s} {'open' if won is None else 'WON' if won else 'lost'}")
    if won is not None: tot[e][0] += c; tot[e][1] += (q if won else 0) - c
for e, (c, p) in tot.items(): print(f"   {e[:60]:60s} ${c:.0f} spent, {p:+.0f}")
