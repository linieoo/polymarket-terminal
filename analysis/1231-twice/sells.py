"""The same question for sales: a slow bot sells into a bid, the real bid stays in the book, half a minute later it sells into the same bid again.
Raw fills of 26-31 Dec; a sale at the price (within 0.05c) of an earlier sale of the same shares; what these sales brought above our fair price at that moment."""
import subprocess, gzip, io, orjson, pandas as pd, numpy as np, collections
F = {}
for f in ("live1230/rows-far", "live1230/rows-slow", "live1231/rows-far", "live1231/rows-slow", "live1231b/rows-far", "live1231b/rows-slow", "live1230/tele-far", "live1230/tele-slow"):
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{f}.jsonl.gz"], capture_output=True).stdout
    try:
        for l in gzip.open(io.BytesIO(b)):
            if b'"fill"' not in l[:200] and b'"fill"' not in l: continue
            r = orjson.loads(l)
            if r.get("type") == "fill": F[(r["bot_id"], r["trade_id"], r["ts"])] = (r["bot_id"], r["asset"], r["ts"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, r.get("liquidity"), r.get("fair"), r["slug"], r.get("source"), (r.get("market_info") or {}).get("yes"), (r.get("market_info") or {}).get("no"))
    except EOFError: pass
D = pd.DataFrame(F.values(), columns="bot asset ts side px sh liq fair slug source yes_t no_t".split()).sort_values("ts"); D.to_pickle("allfills.pkl"); D = D[D.liq == "taker"]; D.to_pickle("slowfills.pkl"); print(len(D), pd.to_datetime(D.ts.min(), unit="ms"), pd.to_datetime(D.ts.max(), unit="ms"))
for side in ("SELL", "BUY"):
    out = []
    for (b, a), x in D[D.side == side].groupby(["bot", "asset"]):
        seen = []
        for r in x.itertuples():
            same = [t for t, p in seen if abs(p - r.px) < .0006]; out.append((b, r.px * r.sh, (r.ts - max(same)) / 60000 if same else np.nan)); seen.append((r.ts, r.px))
    O = pd.DataFrame(out, columns="bot usd again".split()); print("\n" + side)
    for b, x in O.groupby("bot"):
        if len(x) >= 25: print(f"{b:5} {len(x):4} trades ${x.usd.sum():6.0f} | again at a price it had taken there: {100 * x.usd[x.again.notna()].sum() / x.usd.sum():3.0f}% of the money; within 2 min {100 * x.usd[x.again <= 2].sum() / x.usd.sum():3.0f}%, 10 min {100 * x.usd[x.again <= 10].sum() / x.usd.sum():3.0f}%, an hour {100 * x.usd[x.again <= 60].sum() / x.usd.sum():3.0f}%")
