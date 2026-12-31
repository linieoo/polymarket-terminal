"""v4b (and the other slow bots): were the shares still there later?  Its real paper buys against the tape of best offers (one row every 5 s)."""
import pandas as pd, numpy as np, gzip, orjson, subprocess, io, glob, bisect, collections
def rows(d, n):
    b = subprocess.run(["git", "-C", "/home/user/ad", "show", f"origin/audit-data:{d}/{n}"], capture_output=True).stdout
    for l in gzip.open(io.BytesIO(b)): yield orjson.loads(l)
seen, F, S, M, c = set(), [], {}, [], collections.Counter()
for d, n in (("live1230", "tele-slow.jsonl.gz"), ("live1230", "rows-slow.jsonl.gz"), ("live1231", "rows-slow.jsonl.gz"), ("live1231b", "rows-slow.jsonl.gz")):
    for x in rows(d, n):
        k = x.get("type"); c[d, n, k] += 1
        if x.get("bot_id") != "v4b": continue
        if k == "fill" and x["trade_id"] not in seen: seen.add(x["trade_id"]); F.append(x)
        elif k == "missed": M.append(x)
        elif k == "settlement": S[x["asset"]] = x
print({k: v for k, v in c.items()})
print("v4b buys", len(F), "missed", len(M), "settled", len(S))
pd.to_pickle((F, S, M), "v4b.pkl")
for x in F[:2]: print({k: x[k] for k in ("ts", "slug", "limit", "fair", "edge", "left_h", "price_u", "size_u")})
