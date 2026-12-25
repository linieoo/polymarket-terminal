"""Offers that were gone within a second against those that stayed: v9 buys at once, v9s only what has been there for a second (same rule otherwise)."""
import json, gzip, orjson, numpy as np, pandas as pd
W = {**json.load(open("/home/user/slowcheck/results.json")), **json.load(open("results.json")), **json.load(open("noon/results.json"))}; F = {}
for f in ("slow1224", "judge1225", "noon1225"):
    for l in gzip.open(f"/home/user/audit/d/{f}/slow-telemetry.jsonl.gz", "rb"):
        if b'"fill"' not in l or b'"BUY"' not in l: continue
        r = orjson.loads(l)
        if r["type"] != "fill" or r["side"] != "BUY" or r["ts"] < 1797913980000 or r["liquidity"] != "taker": continue
        m = r["market_info"]; F[r["bot_id"], r["asset"], r["ts"], r["price_u"], r["size_u"]] = (r["bot_id"], r["slug"], m.get("coin"), m.get("kind"), m.get("end"), r["ts"], r["asset"] == m["yes"], r["price_u"] / 1e6, r["size_u"] / 1e6, float(r["fee"]), r.get("fair"))
F = pd.DataFrame(F.values(), columns="bot slug coin kind T ts yes p n fee fair".split()).sort_values("ts"); F["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(F.slug, F.yes)]; F = F[F.won.notna()]; F["c"] = 100 * (F.won - F.p - F.fee / F.n); F["gap"] = 100 * (F.fair - F.p - F.fee / F.n); F.to_pickle("allfills.pkl")
def j(g):
    if len(g) < 8: return f"{len(g)} buys"
    m = g.c.mean(); e = (g.c - m).groupby(g["T"]).sum(); return f"{len(g):4d} buys {g['T'].nunique():3d} ends: said {g.gap.mean():+.1f}c got {m:+5.1f}c (+-{np.sqrt((e**2).sum())/len(g):.1f})"
g = F[(F.bot == "v9") & (F.kind != "15m")].copy(); s = F[F.bot == "v9s"]; S = {}
for x in s.itertuples(): S.setdefault((x.slug, x.yes), []).append(x.ts)
g["stay"] = [any(-500 <= t - x.ts <= 15000 for t in S.get((x.slug, x.yes), ())) for x in g.itertuples()]
g["side"] = np.where(g.p >= .5, "ahead", "behind")
print("v9's buys:", j(g)); print("  v9s got it too (there for a second):", j(g[g.stay])); print("  v9s didn't:                         ", j(g[~g.stay]))
for sd, h in g.groupby("side"): print(" ", sd, "| stayed", j(h[h.stay]), "| gone", j(h[~h.stay]))
for d, h in g.groupby(pd.to_datetime(g["T"] - 5 * 3600, unit="s").dt.strftime("%d")): print("  ends on", d, "| stayed", j(h[h.stay]), "| gone", j(h[~h.stay]))
q = s[s.kind != "15m"]; print("v9s's own buys:", j(q))
