"""Rewards, quotes and holdings of the reward bots hour by hour."""
import gzip, orjson, collections, time, numpy as np, pandas as pd
R = collections.Counter(); O = {}; Q = {}; F = collections.Counter()
for l in gzip.open("/home/user/audit/d/judge1225/rewards-telemetry.jsonl.gz", "rb"):
    r = orjson.loads(l); y = r["type"]; b = r.get("bot_id"); h = int(r["ts"] / 3.6e6)
    if y == "reward": R[b, h] += r["usd"]
    elif y == "open_value": O[b, h] = (r["cash"], r["value"], r.get("pays_a_day", 0), r["cost"])
    elif y == "quoting":
        m = r["markets"]; both = sum(1 for x in m.values() if x[0] and x[1]); one = sum(1 for x in m.values() if bool(x[0]) != bool(x[1])); Q[b, h] = (len(m), both, one, sum(x[2] for x in m.values()), sum(1 for x in m.values() if x[2] > 0), sum(1 for x in m.values() if x[2] > 0 and x[0] and x[1]))
    elif y == "fill": F[b, h] += 1
pd.to_pickle((R, O, Q, F), "byhour.pkl")
hs = sorted({h for _, h in R}); hs = [h for h in hs if h >= hs[-1] - 62]
for b in ("r13", "r18", "r14", "r6", "r10"):
    print(b, "hour NY | $ an hour | promised a day | chosen markets, both sides quoted | one-sided | cash | fills")
    for h in hs[::3]:
        t = time.strftime("%d %H:%M", time.gmtime(h * 3600 - 5 * 3600)); q = Q.get((b, h), (0,) * 6); o = O.get((b, h), (0, 0, 0, 0)); print(f"   {t}  {sum(R[b, h + i] for i in range(3)) / 3:6.2f}  {o[2]:7.0f}  {q[4]:4d} {q[5]:4d}  {q[2]:4d}  {o[0]:6.0f} {o[1]:6.0f}  {sum(F[b, h + i] for i in range(3)):4d}")
