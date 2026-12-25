"""Every v bot over all recorded days: what it bought on the side that is ahead and behind, held to the end, and what its early sales changed.   perbot.py (reads slow-telemetry of slow1224, judge1225, noon1225 and the real results)"""
import gzip, orjson, json, numpy as np, pandas as pd
W = {**json.load(open("/home/user/slowcheck/results.json")), **json.load(open("results.json")), **json.load(open("noon/results.json"))}; S = {}
for f in ("slow1224", "judge1225", "noon1225"):
    for l in gzip.open(f"/home/user/audit/d/{f}/slow-telemetry.jsonl.gz", "rb"):
        if b'"fill"' not in l: continue
        r = orjson.loads(l)
        if r["type"] != "fill" or not r["bot_id"].startswith("v"): continue
        m = r.get("market_info") or {}; S[r["bot_id"], r["ts"], r["slug"], r["asset"], r["side"], r["price_u"], r["size_u"]] = (r["bot_id"], r["ts"], r["slug"], m.get("kind"), m.get("end"), r["asset"] == m.get("yes"), r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, float(r["fee"]))
F = pd.DataFrame(S.values(), columns="bot ts slug kind T yes act p n fee".split()); F["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(F.slug, F.yes)]
B = F[(F.act == "BUY") & F.won.notna()].copy(); B["cost"] = B.p * B.n + B.fee; B["pnl"] = B.won * B.n - B.cost; B["side"] = np.where(B.p >= .5, "ahead", "behind")
C = F[(F.act == "SELL") & F.won.notna()].copy(); C["pnl"] = (C.p - C.won) * C.n - C.fee
def j(g):
    if not len(g): return "-"
    c, x = g.cost.sum(), g.pnl.sum(); r = x / c; e = (g.pnl - r * g.cost).groupby(g["T"]).sum(); return f"{len(g):5d} buys {g['T'].nunique():3d} ends ${c:6.0f} {x:+6.0f} = {100*r:+6.1f}% (+-{100*np.sqrt((e ** 2).sum())/c:4.1f})"
for b, g in sorted(B.groupby("bot"), key=lambda x: x[1].pnl.sum() / x[1].cost.sum()): print(f"{b:5s} held {j(g)} | ahead {j(g[g.side=='ahead'])} | behind {j(g[g.side=='behind'])} | sales against holding {C[C.bot==b].pnl.sum():+6.0f}")
