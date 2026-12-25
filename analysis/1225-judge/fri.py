"""Friday's look at the slow bots: where each stands, and every buy since Thursday 09:13 UTC at the real end of its market.   fri.py TELEMETRY"""
import sys, gzip, json, orjson, collections, numpy as np, pandas as pd, datetime as D
W = json.load(open("results.json")); T0 = 1798103580000; F = []; OV = {}; first = {}
runs = collections.defaultdict(list)
for l in gzip.open(sys.argv[1], "rb"):
    r = orjson.loads(l); t = r["type"]
    if t == "open_value": OV[r["bot_id"]] = r; first.setdefault(r["bot_id"], r)
    if t != "fill": continue
    m = r.get("market_info") or {}
    F.append((r["bot_id"], r["slug"], m.get("coin"), m.get("kind"), m.get("end"), r["ts"], r["asset"] == m.get("yes"), r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, float(r["fee"]), r.get("fair"), r["liquidity"]))
F = pd.DataFrame(F, columns="bot slug coin kind T ts yes act p n fee fair liq".split()); F.to_pickle("fills.pkl")
F["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(F.slug, F.yes)]
print(len(F), "fills,", D.datetime.fromtimestamp(F.ts.min() / 1e3, D.timezone.utc).strftime("%d %b %H:%M"), "to", D.datetime.fromtimestamp(F.ts.max() / 1e3, D.timezone.utc).strftime("%d %b %H:%M"), "| result known for", f"{F.won.notna().mean():.0%}")
print("keys of an open_value row:", list(next(iter(OV.values())).keys()))
B = F[(F.act == "BUY") & (F.ts >= T0) & F.won.notna()].copy(); B["cost"] = B.p * B.n + B.fee; B["pnl"] = B.won * B.n - B.cost; B["side"] = np.where(B.p >= .5, "leading", "behind")
def j(g):
    c, x = g.cost.sum(), g.pnl.sum(); r = x / c; e = (g.pnl - r * g.cost).groupby(g["T"]).sum(); se = np.sqrt((e ** 2).sum()) / c
    return f"{len(g):5d} buys, {g.slug.nunique():4d} markets, {g['T'].nunique():3d} ends, ${c:7.0f} -> {x:+7.0f} = {100*r:+6.1f}% (+-{100*se:4.1f})"
B.to_pickle("buys.pkl")
if __name__ == "__main__":
    print("\nEVERY BUY HELD TO THE END, by bot")
    for b, g in sorted(B.groupby("bot"), key=lambda x: -x[1].pnl.sum()): print(f"{b:6s} {j(g)}  now {float(OV[b]['cash']) if b in OV and 'cash' in OV[b] else 0:7.0f}")
