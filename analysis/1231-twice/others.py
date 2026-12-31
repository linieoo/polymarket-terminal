"""The same count for every other paper service: takers that sell (or buy) again at a price they had just taken in the same market, at most two minutes (Kalshi, weather: ten) apart."""
import subprocess, gzip, io, orjson, pandas as pd, numpy as np, sys
F = {}
L = [l for l in subprocess.run(["git", "-C", "/home/user/ad", "ls-tree", "-r", "--name-only", "origin/audit-data"], capture_output=True, text=True).stdout.split() if l.startswith(("live1230/", "live1231/", "live1231b/")) and any(k in l for k in sys.argv[1:])]
print(L)
for f in L:
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{f}"], capture_output=True).stdout
    try:
        for l in gzip.open(io.BytesIO(b)):
            if b'"fill"' not in l: continue
            r = orjson.loads(l)
            if r.get("type") == "fill" and r.get("liquidity") == "taker": F[(r["bot_id"], r["trade_id"], r["ts"])] = (r["bot_id"], r["asset"], r["ts"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, r.get("fair"), r["slug"])
    except EOFError: pass
D = pd.DataFrame(F.values(), columns="bot asset ts side px sh fair slug".split()).sort_values(["bot", "asset", "side", "ts"]); D["usd"] = D.px * D.sh
D["again"] = False
for (b, a, s), x in D.groupby(["bot", "asset", "side"]):
    if len(x) < 2: continue
    seen = {}
    for i, r in zip(x.index, x.itertuples()):
        k = round(r.px, 3); D.loc[i, "again"] = k in seen and 3000 < r.ts - seen[k] < 600_000; seen[k] = r.ts
g = D.groupby(["bot", "side"]).agg(n=("usd", "size"), usd=("usd", "sum")); g["again"] = D[D.again].groupby(["bot", "side"]).size(); g["again_usd"] = D[D.again].groupby(["bot", "side"]).usd.sum(); g = g.fillna(0); g["share"] = (100 * g.again_usd / g.usd).round(1); print(g[g.again > 0].round(0).sort_values("again_usd").tail(24).to_string())
x = D[D.again & (D.side == "SELL") & D.fair.notna()].copy(); x["gain"] = x.sh * (x.px - .01 * x.px * (1 - x.px) - x.fair); print("gained by the repeated sales against the bot's own fair price:", x.groupby("bot").gain.sum().round(1).to_dict())
print("a day, last rows:", pd.to_datetime(D.ts.max(), unit="ms"), "bots with an own fair price:", sorted(D[D.fair.notna()].bot.unique()))
