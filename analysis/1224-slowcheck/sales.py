"""Early sales of the slow bots since 22 Dec: price got (less fee) against what the share paid at the end. One a market, side and 5 minutes."""
import gzip, json, orjson, numpy as np, pandas as pd
W = json.load(open("/home/user/slowcheck/results.json")); R = []; T0 = 1797913980000
for l in gzip.open("/home/user/audit/d/slow1224/slow-telemetry.jsonl.gz", "rb"):
    if b'"fill"' not in l: continue
    r = orjson.loads(l)
    if r.get("type") != "fill" or r["side"] != "SELL" or r["ts"] < T0: continue
    m = r["market_info"]; s = r["slug"]; w = W.get(s)
    if w is None or not m.get("kind"): continue
    n = r["size_u"] / 1e6; p = r["price_u"] / 1e6
    R.append((r["bot_id"], s, m["coin"], m["kind"], m["end"], r["ts"] / 1000, r["asset"] == m["yes"], p, float(r["fee"]) / n, n, r.get("fair"), float(w == int(r["asset"] == m["yes"])), r["liquidity"]))
S = pd.DataFrame(R, columns="bot slug coin kind T ts yes p fee n fair won liq".split()); S["b5"] = S.ts // 300; S["left"] = (S["T"] - S.ts) / 60
A = S[S.liq == "taker"].sort_values("ts").drop_duplicates(["slug", "yes", "b5"])
def j(g):
    c = 100 * (g.p - g.fee - g.won); m = c.mean(); u = (c - m).groupby(g["T"]).sum(); return f"{len(g):5d} sales in {g.slug.nunique():3d} markets at {100*g.p.mean():4.1f}c, our price then {100*g.fair.mean():4.1f}c, paid at the end {100*g.won.mean():4.1f}c: selling made {m:+5.1f}c (+-{np.sqrt((u**2).sum())/len(g):3.1f})"
for kd in ("15m", "1h", "4h", "strikes", "noon"):
    g = A[A.kind == kd]; print(f"{kd:8s} {j(g)}")
    for nm, h in (("sold at 50c+", g[g.p >= .5]), ("sold under 50c", g[g.p < .5])):
        if len(h) > 15: print(f"   {nm:14s} {j(h)}")
print("all but noon", j(A[A.kind != "noon"]))
